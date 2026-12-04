import { HandPointer } from './hand_pointer.js';
import { HandRemote } from './hand_remote.js';
import { QuickCalibration } from './quick_calibration.js';
import { createHandDetector } from './hand_detector.js';

const PROFILE_KEY = 'carddepths.browser-hand.v2';
const makePointer = parameters => new HandPointer({ ...parameters, stabilize:true, tolerate_unknown:true });
const CONNECTIONS = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],
  [5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[0,17],[17,18],[18,19],[19,20]];

function cameraMessage(error) {
  if (['NotAllowedError','PermissionDeniedError'].includes(error?.name)) return '摄像头权限未开启，请在地址栏允许摄像头后重试。';
  if (error?.name === 'NotFoundError') return '没有找到摄像头，请连接摄像头后重试。';
  if (['NotReadableError','TrackStartError'].includes(error?.name)) return '摄像头暂时不可用，请关闭占用摄像头的程序后重试。';
  return '手势模式未能开启：'+String(error?.message || error);
}

export function createCameraGesture(store, controls, options = {}) {
  const env = options.environment || window;
  const now = options.now || (() => env.performance.now());
  const schedule = options.requestFrame || (callback => env.requestAnimationFrame(callback));
  const unschedule = options.cancelFrame || (id => env.cancelAnimationFrame(id));
  const factory = options.detectorFactory || createHandDetector;
  const state = Vue.reactive({ enabled:false, loading:false, controlling:false, error:'', status:'手势模式未开启',
    fps:0, inferenceMs:0, handDetected:false, pinched:false, calibrated:false, calibrating:false,
    calibrationKind:'center', calibrationStage:'waiting', collecting:false,
    calibrationProgress:0, calibrationPrompt:'', previewVisible:true,
    controlStyle:['remote','numbers','pointer'].includes(options.controlStyle) ? options.controlStyle : 'remote',
    handNumber:0, remoteTarget:'', remoteArea:'', remoteIndex:0, remoteCount:0,
    remotePhase:'waiting', remoteDirection:null, remoteProgress:0, remoteOffset:[0,0] });
  let video = null, canvas = null, context = null, stream = null, detector = null, pointer = makePointer();
  let generation = 0, raf = 0, watchdog = 0, lastVideoTime = -1, lastCapture = -Infinity, lastResult = 0;
  let stamps = [], calibrator = null, appliedProfile = null, savedProfile = null, calibrationMetric = null, device = '';
  let remote = new HandRemote(), remoteContext = '', remoteScene = '';

  function controlHint() {
    return state.controlStyle==='pointer' ? '移动手掌定位，捏合后松开点击' :
      state.controlStyle==='numbers' ? '1–5指选牌，捏合确认；移动后回中' : '一次偏移只走一步，回中后再移动，捏合确认';
  }
  function sceneContext() {
    return JSON.stringify([store.state.sessionId,store.screen?.value,store.combat?.value?.turn,
      store.session?.value?.floor,store.state.pauseOpen,store.state.deckOpen,
      store.state.helpOpen,store.state.confirmEndTurn,store.state.busy]);
  }
  function sceneIdentity() {
    return JSON.stringify([store.state.sessionId,store.screen?.value]);
  }
  function resetRemote({preserveFocus=false,preserveRelease=false} = {}) {
    if (preserveRelease) remote.reset({preserveRelease:true});
    else remote = new HandRemote({...appliedProfile?.pointer,style:state.controlStyle==='numbers'?'numbers':'remote',
      center:appliedProfile?.summary?.center});
    remoteContext=sceneContext();
    remoteScene=sceneIdentity();
    controls.remoteReset?.({preserveFocus});
    state.handNumber=state.remoteIndex=state.remoteCount=0;
    state.remoteTarget=state.remoteArea='';
    state.remotePhase='waiting';
    state.remoteDirection=null;
    state.remoteProgress=0;
    state.remoteOffset=[0,0];
  }
  function setControlStyle(style) {
    if (!['remote','numbers','pointer'].includes(style) || style===state.controlStyle) return;
    state.controlStyle=style;
    cancel('控制方式已切换，请先松开手指');
    if (state.controlling) state.status=controlHint();
  }

  function attach(nextVideo, nextCanvas) { video = nextVideo; canvas = nextCanvas; context = null; }
  function cancel(reason) {
    pointer.reset();
    resetRemote();
    controls.cancelPointer(reason);
    store.state.pointerTracking = false;
    state.pinched = false;
  }
  function pauseControl() {
    state.controlling = false;
    cancel('手势控制已暂停');
    if (state.enabled && !state.loading) state.status = '仅检测手势，不会操作游戏';
  }
  function stop() {
    generation += 1;
    state.enabled = state.loading = state.controlling = state.calibrating = state.collecting = false;
    state.error = '';
    store.state.browserGestureActive = false;
    unschedule(raf);
    env.clearInterval(watchdog);
    raf = watchdog = 0;
    cancel('手势模式已关闭');
    const oldStream = stream, oldDetector = detector;
    stream = detector = null;
    oldStream?.getTracks().forEach(track => track.stop());
    oldDetector?.close();
    if (video) video.srcObject = null;
    if (canvas) context?.clearRect(0, 0, canvas.width, canvas.height);
    state.handDetected = false;
    state.status = '手势模式已关闭，摄像头已释放';
    calibrator = null;
  }
  function fail(error) {
    stop();
    state.error = cameraMessage(error);
  }
  function loadCalibration() {
    savedProfile = null;
    try {
      const saved = JSON.parse(env.localStorage.getItem(PROFILE_KEY) || 'null');
      if (saved?.version !== 2 || saved.device !== device || !['world','image'].includes(saved.metric)) return;
      const parameters = saved.profile?.pointer;
      if (!parameters || !['close_ratio','release_ratio','debounce_ms','smoothing_ms','active_rect'].every(key => key in parameters)) return;
      makePointer(parameters);
      if (saved.profile?.summary?.kind === 'quick-tune') savedProfile = saved;
    } catch (_) { /* A corrupt profile never blocks the automatic default. */ }
  }
  function prepare(mode) {
    if (!state.enabled || state.loading) return;
    pauseControl();
    state.calibrated = mode === 'tune' && appliedProfile !== null;
    state.calibrating = true;
    state.previewVisible = true;
    state.calibrationKind = mode;
    state.calibrationStage = 'waiting';
    state.calibrationProgress = 0;
    state.collecting = false;
    state.error = '';
    pointer = makePointer();
    calibrationMetric = null;
    calibrator = new QuickCalibration({ mode });
    state.calibrationPrompt = calibrator.feed(null, now()).prompt;
  }
  function beginCalibration() { prepare('tune'); }
  function recenter() { prepare('center'); }
  function startControl() {
    if (!state.enabled || state.loading || !appliedProfile) return;
    calibrator = null;
    state.calibrating = state.collecting = false;
    state.calibrated = true;
    pointer = makePointer(appliedProfile.pointer);
    cancel('先张开拇指和食指，再捏合确认');
    state.controlling = true;
    state.status = controlHint();
  }
  function calibrationFrame(observed, timestamp) {
    if (!calibrator) return;
    // A frame already in flight when preparation starts is not a new observation.
    if (calibrator.lastTimestamp !== null && timestamp < calibrator.lastTimestamp) return;
    const metric = observed?.ratio_source || 'image';
    if (observed && calibrationMetric === null) calibrationMetric = metric;
    if (observed && metric !== calibrationMetric && state.calibrationKind === 'center') {
      calibrator.reset();
      calibrationMetric = metric;
    }
    // Never mix two geometric measures in the same sampling window.
    const reading = observed && metric === calibrationMetric ? observed : null;
    const result = calibrator.feed(reading, timestamp);
    state.calibrationStage = result.phase;
    state.calibrationPrompt = result.prompt;
    state.calibrationProgress = result.progress;
    state.collecting = result.progress > 0 && result.phase !== 'ready';
    if (result.phase === 'ready' && result.profile) {
      const profile = result.profile;
      if (state.calibrationKind === 'center' && savedProfile?.metric === calibrationMetric) {
        profile.pointer.close_ratio = savedProfile.profile.pointer.close_ratio;
        profile.pointer.release_ratio = savedProfile.profile.pointer.release_ratio;
        profile.summary.kind = 'quick-tune';
        profile.summary.saved_thresholds = true;
      }
      appliedProfile = profile;
      const record = { version:2, device, metric:calibrationMetric || 'image', profile };
      try { env.localStorage.setItem(PROFILE_KEY, JSON.stringify(record)); } catch (_) {}
      if (profile.summary.kind === 'quick-tune') savedProfile = record;
      startControl();
      if (profile.summary.kind === 'auto-center' || profile.summary.saved_thresholds) state.previewVisible = false;
      state.status = controlHint();
    }
  }
  function draw(hands) {
    if (!canvas || !state.previewVisible) return;
    const width = video.videoWidth || 640, height = video.videoHeight || 480;
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    context ||= canvas.getContext('2d');
    if (!context) return;
    context.clearRect(0,0,width,height);
    context.strokeStyle = '#c8a54a'; context.lineWidth = 2;
    const threshold=remote.navigation.threshold;
    const [cx,cy]=remote.center || pointer.observation?.center || [.5,.5];
    const [left,top,right,bottom] = state.controlStyle==='pointer' ? pointer.active_rect :
      [cx-threshold,cy-threshold*1.2,cx+threshold,cy+threshold*1.2];
    context.strokeRect(left*width, top*height, (right-left)*width, (bottom-top)*height);
    if (state.controlStyle!=='pointer') {
      context.strokeStyle='#7f9d94';
      context.strokeRect((cx-threshold*.55)*width,(cy-threshold*.55)*height,threshold*1.1*width,threshold*1.1*height);
    }
    context.strokeStyle = '#7f9d94'; context.fillStyle = '#e9dfc9';
    for (const hand of hands) {
      for (const [a,b] of CONNECTIONS) {
        context.beginPath(); context.moveTo(hand[a][0]*width,hand[a][1]*height);
        context.lineTo(hand[b][0]*width,hand[b][1]*height); context.stroke();
      }
      for (const [x,y] of hand) { context.beginPath(); context.arc(x*width,y*height,3,0,Math.PI*2); context.fill(); }
    }
  }
  async function loop(token) {
    if (token !== generation || !state.enabled) return;
    try {
      const timestamp = now();
      if (!env.document.hidden && video?.readyState >= 2 && video.currentTime !== lastVideoTime && timestamp-lastCapture >= 40) {
        lastVideoTime = video.currentTime;
        lastCapture = timestamp;
        const result = await detector.detect(video, timestamp);
        if (token !== generation || !state.enabled) return;
        if (env.document.hidden || now()-timestamp > 250) {
          cancel('画面处理延迟，已取消当前手势');
        } else {
          const hands = (result.landmarks || []).filter(hand => hand.length === 21)
            .map(hand => hand.map(point => [1-point.x, point.y, point.z]));
          const identities = (result.landmarks || []).map((_,index) => {
            const category = result.handedness?.[index]?.[0];
            return category?.score >= .7 ? category.categoryName : null;
          });
          // Keep identities parallel when an invalid detector result is filtered out.
          const ids = identities.filter((_,index) => result.landmarks[index].length === 21);
          const worlds = (result.landmarks || []).map((_,index) => result.worldLandmarks?.[index] || null)
            .filter((_,index) => result.landmarks[index].length === 21);
          const wasControlling = state.controlling;
          const packet = pointer.step(hands, timestamp, ids, worlds);
          state.handDetected = hands.length > 0;
          state.pinched = packet.tracking && packet.pinched && pointer.armed;
          state.inferenceMs = result.inferenceMs || 0;
          lastResult = now();
          stamps.push(lastResult); if (stamps.length > 45) stamps.shift();
          state.fps = stamps.length > 1 ? (stamps.length-1)*1000/(stamps.at(-1)-stamps[0]) : 0;
          calibrationFrame(pointer.observation, timestamp);
          if (wasControlling && state.controlling) {
            if (state.controlStyle==='pointer') {
              controls.pointerFrame(packet);
              state.status = !packet.tracking ? '手部未就绪：请正对镜头，自然展开手指' :
                !pointer.armed ? '请先张开拇指和食指' : state.pinched ? '捏合中，松开完成操作' : controlHint();
            } else {
              if (remoteContext!==sceneContext()) {
                const sameScene=remoteScene===sceneIdentity();
                resetRemote({preserveFocus:sameScene,preserveRelease:true});
              }
              const selected=pointer.observation && ['tracking','closed_fingers'].includes(pointer.last_reason) ?
                hands.findIndex(hand => pointer.last_wrist && hand[0].slice(0,2).every((v,i) => v===pointer.last_wrist[i])) : -1;
              const reading=remote.step({hand:selected>=0?hands[selected]:null,worldHand:worlds[selected],
                observation:pointer.observation,timestamp,blocked:Boolean(store.state.busy)});
              state.pinched=reading.pinched;
              state.handNumber=reading.number;
              state.status=reading.status;
              state.remotePhase=reading.navigation.phase;
              state.remoteDirection=reading.navigation.direction;
              state.remoteProgress=reading.navigation.progress;
              state.remoteOffset=reading.navigation.offset;
              store.state.pointerTracking=selected>=0 && !store.state.busy;
              store.state.pointerConnected=true;
              store.state.pointerPinched=reading.pinched;
              store.state.pointerReason=reading.status;
              for (const event of reading.events) {
                if (event.type==='navigate') controls.remoteNavigate?.(event.direction);
                else if (event.type==='digit') controls.remoteDigit?.(event.number);
                else if (event.type==='confirm') controls.remoteConfirm?.();
              }
              const info=controls.remoteRefresh?.() || controls.remoteInfo?.() || {};
              state.remoteTarget=info.label || '';
              state.remoteArea=info.group || '';
              state.remoteIndex=info.index || 0;
              state.remoteCount=info.count || 0;
            }
          }
          draw(hands);
        }
      }
    } catch (error) { if (token === generation) fail(error); }
    if (token === generation && state.enabled) raf = schedule(() => loop(token));
  }
  async function start() {
    if (state.enabled || state.loading) return;
    const token = ++generation;
    state.enabled = state.loading = true;
    state.error = '';
    state.previewVisible = true;
    state.status = '请允许游戏使用摄像头';
    store.state.browserGestureActive = true;
    cancel('正在开启游戏内手势模式');
    try {
      if (!video) throw new Error('摄像头面板尚未就绪，请刷新页面后重试');
      const media = env.navigator.mediaDevices;
      if (!media?.getUserMedia) throw new Error('请通过 localhost 或 HTTPS 打开游戏，并使用支持摄像头的浏览器');
      const acquired = await media.getUserMedia({ video:{ width:{ideal:640}, height:{ideal:480}, facingMode:'user' }, audio:false });
      if (token !== generation) { acquired.getTracks().forEach(track => track.stop()); return; }
      stream = acquired;
      const track = stream.getVideoTracks()[0];
      track?.addEventListener('ended', () => { if (token === generation) fail(new Error('摄像头已断开，请重新开启')); });
      const settings = track?.getSettings() || {};
      device = settings.deviceId || 'default';
      video.srcObject = stream;
      await video.play();
      if (token !== generation) return;
      state.status = '正在准备手部识别，请稍候';
      const created = await factory();
      if (token !== generation) { created.close(); return; }
      detector = created;
      pointer = makePointer();
      appliedProfile = null;
      state.calibrated = false;
      loadCalibration();
      state.loading = false;
      state.status = '张开手掌，停稳一下即可自动开始';
      recenter();
      stamps = []; lastVideoTime = -1; lastCapture = -Infinity; lastResult = now();
      watchdog = env.setInterval(() => {
        if (state.enabled && (env.document.hidden || now()-lastResult > 350)) {
          cancel('摄像头画面暂停，已取消当前手势');
          state.handDetected = false;
          if (state.controlling) state.status = '画面暂停，当前手势已取消；恢复画面后先张开手指';
          if (state.collecting) {
            state.collecting = false;
            calibrator?.feed(null, now());
            state.calibrationProgress = 0;
            state.calibrationPrompt = '画面暂停。恢复后张开手掌，停稳一下即可。';
          }
        }
      }, 150);
      raf = schedule(() => loop(token));
    } catch (error) { if (token === generation) fail(error); }
  }
  function onVisibility() {
    if (!env.document.hidden) return;
    cancel('页面未显示，已暂停当前手势');
    if (calibrator) {
      calibrator.feed(null, now());
      state.collecting = false;
      state.calibrationProgress = 0;
    }
  }
  env.document.addEventListener('visibilitychange', onVisibility);
  return { state, start, stop, attach, recenter, beginCalibration, startControl, pauseControl, setControlStyle,
    togglePreview() { state.previewVisible = !state.previewVisible; },
    destroy() { stop(); env.document.removeEventListener('visibilitychange', onVisibility); },
  };
}
