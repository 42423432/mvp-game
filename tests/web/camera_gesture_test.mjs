// Camera mode lifecycle tests use the real controller, geometry and Vue reactive state.
// Fake browser media and a manually stepped frame queue never open a physical camera.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { JSDOM } from 'jsdom';
import { createCameraGesture } from '../../frontend/webview/camera_gesture.js';
import { buildCalibration, measureHand } from '../../frontend/webview/hand_pointer.js';
import { handPose } from './helpers/hand_fixture.mjs';

const vueWindow = new JSDOM('', {runScripts:'dangerously'}).window;
vueWindow.eval(fs.readFileSync(new URL('../../frontend/webview/vendor/vue.global.prod.js', import.meta.url), 'utf8'));
globalThis.Vue = vueWindow.Vue;
test.after(() => vueWindow.close());
const PROFILE_KEY = 'carddepths.browser-hand.v2';
const OLD_PROFILE_KEY = 'carddepths.browser-hand.v1';

function hand(closed = false, dx = 0, dy = 0) {
  const x = .4;
  const points = Array.from({length:21}, () => [x,.5,0]);
  Object.assign(points, {0:[x,.65,0], 5:[x-.08,.45,0], 9:[x,.42,0], 13:[x+.04,.45,0],
    17:[x+.08,.48,0], 8:[x-.05,.25,0], 4:[closed ? x-.04 : x+.12,.25,0]});
  for (const [pip,tip,offset] of [[10,12,0],[14,16,.04],[18,20,.08]]) {
    points[pip] = [x+offset,.35,0]; points[tip] = [x+offset,.20,0];
  }
  return points.map(([px,py,z]) => [px+dx,py+dy,z]);
}

function resultFor(points = hand()) {
  return { landmarks:points ? [points.map(([x,y,z]) => ({x:1-x,y,z}))] : [],
    handedness:points ? [[{categoryName:'Left', score:.99}]] : [], inferenceMs:8 };
}

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes,no) => {resolve=yes; reject=no;});
  return {promise,resolve,reject};
}

const flush = async () => { for (let i=0; i<6; i++) await Promise.resolve(); };

function savedProfile(device = 'fake-camera', metric = 'image') {
  const profile = buildCalibration(Array(30).fill(measureHand(hand()).ratio), Array(30).fill(measureHand(hand(true)).ratio),
    {top_left:[.2,.2],bottom_right:[.8,.8]});
  profile.pointer.close_ratio = .31;
  profile.pointer.release_ratio = .57;
  profile.summary.kind = 'quick-tune';
  return JSON.stringify({version:2,device,metric,profile});
}

function setup({media, play, factory, saved = null, oldSaved = null, controlStyle = 'pointer'} = {}) {
  const dom = new JSDOM('', {url:'http://127.0.0.1:8097'}), env = dom.window;
  Object.defineProperty(env.document, 'hidden', {value:false,writable:true,configurable:true});
  let clock = 0, nextId = 0, currentResult = resultFor();
  const frames = new Map(), intervals = new Map(), emitted = [], cancelled = [], remoteEvents=[];
  const metrics = {mediaCalls:0,playCalls:0,factoryCalls:0,detectCalls:0,trackStops:0,detectorCloses:0,canvasClears:0};
  const track = new env.EventTarget();
  track.stop = () => {metrics.trackStops++;};
  track.getSettings = () => ({deviceId:'fake-camera',width:640,height:480});
  const stream = {getTracks:() => [track],getVideoTracks:() => [track]};
  const detector = {async detect() {metrics.detectCalls++; return currentResult;}, close() {metrics.detectorCloses++;}};
  Object.defineProperty(env.navigator, 'mediaDevices', {configurable:true,value:{
    getUserMedia: async constraints => {
      metrics.mediaCalls++;
      assert.equal(constraints.audio,false,'Camera mode must not request the microphone');
      return media ? media({stream,metrics}) : stream;
    },
  }});
  const video = {srcObject:null,currentTime:0,readyState:4,videoWidth:640,videoHeight:480,
    async play() {metrics.playCalls++; return play?.();}};
  const context = Object.fromEntries(['clearRect','strokeRect','beginPath','moveTo','lineTo','stroke','arc','fill'].map(name =>
    [name,() => {if (name === 'clearRect') metrics.canvasClears++;}]));
  const canvas = {width:640,height:480,getContext:() => context};
  env.setInterval = callback => {const id=++nextId; intervals.set(id,callback); return id;};
  env.clearInterval = id => intervals.delete(id);
  if (saved) env.localStorage.setItem(PROFILE_KEY,saved);
  if (oldSaved) env.localStorage.setItem(OLD_PROFILE_KEY,oldSaved);
  const store = {state:Vue.reactive({browserGestureActive:false,pointerTracking:false})};
  const controls = {pointerFrame:packet => emitted.push(packet),cancelPointer:reason => cancelled.push(reason),
    remoteNavigate:direction => remoteEvents.push({type:'navigate',direction}),
    remoteDigit:number => remoteEvents.push({type:'digit',number}),
    remoteConfirm:() => remoteEvents.push({type:'confirm'}),remoteReset:()=>{},
    remoteInfo:()=>({label:'测试目标',group:'手牌',index:1,count:5})};
  const camera = createCameraGesture(store,controls,{environment:env,now:() => clock,...(controlStyle===null?{}:{controlStyle}),
    requestFrame:callback => {const id=++nextId; frames.set(id,callback); return id;},
    cancelFrame:id => frames.delete(id),
    detectorFactory:async () => {metrics.factoryCalls++; return factory ? factory({detector,metrics}) : detector;},
  });
  camera.attach(video,canvas);
  return {camera,env,store,video,track,stream,detector,metrics,frames,intervals,emitted,cancelled,remoteEvents,
    get clock() {return clock;},
    async frame(points = hand(), delta = 50) {
      clock += delta; video.currentTime += delta/1000; currentResult = resultFor(points);
      const entry = frames.entries().next().value;
      assert.ok(entry,'A running camera must schedule its next frame');
      frames.delete(entry[0]);
      await entry[1](clock);
    },
    advance(delta) {clock += delta;},
    watchdog() {for (const callback of intervals.values()) callback();},
    close() {camera.destroy(); dom.window.close();},
  };
}

async function prepare(h, points=hand()) {
  const before=h.emitted.length;
  for (let frame=0; !h.camera.state.controlling && frame<30; frame++) {
    await h.frame(points);
    assert.equal(h.emitted.length,before,'Automatic readiness must never emit a partial calibration gesture');
  }
  assert.equal(h.camera.state.controlling,true,'A steady open hand must automatically enter control');
  assert.equal(h.camera.state.calibrating,false);
  assert.equal(h.camera.state.calibrated,true);
  assert.equal(h.camera.state.calibrationStage,'ready');
}

test('automatic preparation restarts cleanly when world geometry becomes available', async () => {
  let worldReady=false;
  const h=setup({factory:({detector}) => ({
    async detect(...args) {
      const result=await detector.detect(...args);
      return worldReady ? {...result,worldLandmarks:result.landmarks} : result;
    },
    close:() => detector.close(),
  })});
  try {
    await h.camera.start();
    for (let i=0;i<7;i++) await h.frame();
    assert.equal(h.camera.state.controlling,false);
    worldReady=true;
    await prepare(h);
    assert.equal(JSON.parse(h.env.localStorage.getItem(PROFILE_KEY)).metric,'world');
    assert.equal(h.camera.state.enabled,true);
  } finally {h.close();}
});

test('permission rejection shows a readable error and permits a clean retry', async () => {
  const h = setup({media:({stream,metrics}) => {
    if (metrics.mediaCalls === 1) {const error=new Error('denied'); error.name='NotAllowedError'; throw error;}
    return stream;
  }});
  try {
    await h.camera.start();
    assert.equal(h.camera.state.enabled,false);
    assert.equal(h.store.state.browserGestureActive,false);
    assert.match(h.camera.state.error,/权限/);
    assert.equal(h.metrics.factoryCalls,0);
    await h.camera.start();
    assert.equal(h.camera.state.enabled,true);
    assert.equal(h.camera.state.loading,false);
    assert.equal(h.camera.state.error,'');
    assert.equal(h.camera.state.calibrating,true);
    assert.equal(h.emitted.length,0,'Preview may detect hands but must never control the game');
    h.camera.stop();
    assert.equal(h.metrics.trackStops,1);
    assert.equal(h.metrics.detectorCloses,1);
    assert.equal(h.video.srcObject,null);
    assert.equal(h.frames.size,0);
    assert.equal(h.intervals.size,0);
  } finally {h.close();}
});

test('stopping while camera permission is pending releases a late stream', async () => {
  const gate=deferred(), h=setup({media:() => gate.promise});
  try {
    const starting=h.camera.start();
    assert.equal(h.camera.state.loading,true);
    h.camera.stop();
    gate.resolve(h.stream);
    await starting;
    assert.equal(h.camera.state.enabled,false);
    assert.equal(h.metrics.trackStops,1);
    assert.equal(h.metrics.factoryCalls,0);
    assert.equal(h.frames.size,0);
    assert.equal(h.video.srcObject,null);
  } finally {h.close();}
});

test('stopping during video playback or model loading never restarts detection', async () => {
  for (const phase of ['video','model']) {
    const gate=deferred();
    const h=setup(phase === 'video' ? {play:() => gate.promise} : {factory:() => gate.promise});
    try {
      const starting=h.camera.start();
      await flush();
      assert.equal(h.metrics.playCalls,1);
      assert.equal(h.metrics.factoryCalls,phase === 'model' ? 1 : 0);
      h.camera.stop();
      gate.resolve(phase === 'model' ? h.detector : undefined);
      await starting;
      assert.equal(h.camera.state.enabled,false);
      assert.equal(h.metrics.trackStops,1);
      assert.equal(h.metrics.detectorCloses,phase === 'model' ? 1 : 0);
      assert.equal(h.frames.size,0);
      assert.equal(h.intervals.size,0);
      assert.equal(h.video.srcObject,null);
    } finally {h.close();}
  }
});

test('one steady open hand automatically prepares control without sampling buttons or corners', async () => {
  const h=setup();
  try {
    await h.camera.start();
    assert.equal(h.camera.state.calibrating,true);
    assert.equal(h.camera.state.calibrationKind,'center');
    h.camera.startControl();
    assert.equal(h.camera.state.controlling,false,'Control still needs an observed open hand');
    await prepare(h);
    assert.ok(h.clock >= 900 && h.clock <= 1200,'Readiness takes about one observed second');
    const profile=JSON.parse(h.env.localStorage.getItem(PROFILE_KEY));
    assert.equal(profile.device,'fake-camera');
    assert.equal(profile.metric,'image');
    assert.equal(profile.version,2);
    assert.equal(profile.profile.summary.kind,'auto-center');
    assert.ok(profile.profile.summary.samples >= 12);
    assert.ok(profile.profile.pointer.close_ratio < profile.profile.pointer.release_ratio);
    const [left,top,right,bottom]=profile.profile.pointer.active_rect;
    assert.ok(Math.abs(right-left-.55)<1e-10 && Math.abs(bottom-top-.45)<1e-10);
    for (let i=0;i<3;i++) await h.frame(hand());
    for (let i=0;i<3;i++) await h.frame(hand(true));
    for (let i=0;i<3;i++) await h.frame(hand());
    assert.equal(h.emitted.filter(packet => packet.phase==='down').length,1);
    assert.equal(h.emitted.filter(packet => packet.phase==='up').length,1);
    h.camera.pauseControl();
    const count=h.emitted.length;
    await h.frame(hand());
    assert.equal(h.emitted.length,count,'Pausing returns to preview without publishing');
  } finally {h.close();}
});

test('saved fine-tuning retains thresholds but every startup recenters the operating range', async () => {
  const saved=savedProfile();
  const resumed=setup({saved});
  try {
    resumed.track.getSettings=() => ({deviceId:'fake-camera',width:1280,height:720});
    resumed.video.videoWidth=1280; resumed.video.videoHeight=720;
    await resumed.camera.start();
    assert.equal(resumed.camera.state.calibrated,false);
    assert.equal(resumed.camera.state.calibrating,true);
    assert.equal(resumed.camera.state.controlling,false,'Stored thresholds do not skip observing the current hand');
    assert.equal(resumed.emitted.length,0);
    const moved=hand(false,.15,-.10);
    await prepare(resumed,moved);
    const record=JSON.parse(resumed.env.localStorage.getItem(PROFILE_KEY));
    assert.equal(record.profile.pointer.close_ratio,.31);
    assert.equal(record.profile.pointer.release_ratio,.57);
    assert.equal(record.profile.summary.kind,'quick-tune');
    assert.equal(record.profile.summary.saved_thresholds,true);
    assert.notDeepEqual(record.profile.pointer.active_rect,JSON.parse(saved).profile.pointer.active_rect);
    const center=measureHand(moved).center;
    const rect=record.profile.pointer.active_rect;
    assert.ok(Math.abs((rect[0]+rect[2])/2-center[0])<1e-10);
    assert.ok(Math.abs((rect[1]+rect[3])/2-center[1])<1e-10);
  } finally {resumed.close();}
});

test('device changes, incompatible metrics and damaged configurations fall back to automatic defaults', async () => {
  const malformed=JSON.stringify({version:2,device:'fake-camera',metric:'image',profile:{summary:{kind:'quick-tune'}}});
  const unsafe=JSON.parse(savedProfile());
  unsafe.profile.pointer.close_ratio=unsafe.profile.pointer.release_ratio+1;
  for (const saved of [savedProfile('another-camera'),savedProfile('fake-camera','world'),malformed,JSON.stringify(unsafe)]) {
    const h=setup({saved});
    try {
      await h.camera.start();
      assert.equal(h.camera.state.calibrated,false,'Incomplete or another-device settings cannot enable control');
      assert.equal(h.camera.state.calibrating,true);
      h.camera.startControl();
      assert.equal(h.camera.state.controlling,false);
      await prepare(h);
      const record=JSON.parse(h.env.localStorage.getItem(PROFILE_KEY));
      assert.equal(record.profile.summary.kind,'auto-center');
      assert.notEqual(record.profile.pointer.close_ratio,.31);
    } finally {h.close();}
  }
});

test('legacy four-point profiles cannot restore an inaccurate narrow operating range', async () => {
  const old=JSON.parse(savedProfile());
  old.version=1;
  old.device='fake-camera:640:480';
  old.profile.pointer.active_rect=[.4,.4,.41,.41];
  const h=setup({oldSaved:JSON.stringify(old)});
  try {
    await h.camera.start();
    await prepare(h);
    const record=JSON.parse(h.env.localStorage.getItem(PROFILE_KEY));
    assert.equal(record.profile.summary.kind,'auto-center');
    assert.notDeepEqual(record.profile.pointer.active_rect,old.profile.pointer.active_rect);
    assert.ok(Math.abs(record.profile.pointer.active_rect[2]-record.profile.pointer.active_rect[0]-.55)<1e-10);
  } finally {h.close();}
});

test('optional fine-tuning samples open and pinch automatically without game input, and can be skipped', async () => {
  const h=setup();
  try {
    await h.camera.start(); await prepare(h);
    await h.frame(hand());
    const before=h.emitted.length;
    h.camera.beginCalibration();
    assert.equal(h.camera.state.calibrationKind,'tune');
    assert.equal(h.camera.state.controlling,false);
    for (let frame=0; h.camera.state.calibrationStage !== 'pinch' && frame<25; frame++) {
      await h.frame(hand());
      assert.equal(h.emitted.length,before,'The open stage only measures readiness');
    }
    assert.equal(h.camera.state.calibrationStage,'pinch');
    for (let frame=0; !h.camera.state.controlling && frame<25; frame++) {
      await h.frame(hand(true));
      assert.equal(h.emitted.length,before,'The pinch used for tuning is never a game click');
    }
    assert.equal(h.camera.state.controlling,true);
    const record=JSON.parse(h.env.localStorage.getItem(PROFILE_KEY));
    assert.equal(record.profile.summary.kind,'quick-tune');
    assert.ok(record.profile.summary.open.count >= 10 && record.profile.summary.pinch.count >= 10);
    h.camera.beginCalibration();
    await h.frame(hand());
    assert.equal(h.camera.state.calibrating,true);
    h.camera.startControl();
    assert.equal(h.camera.state.calibrating,false,'Skipping fine-tuning restores the existing usable profile');
    assert.equal(h.camera.state.controlling,true);
    await h.frame(hand());
    assert.ok(h.emitted.length>before);
  } finally {h.close();}
});

test('lost hands, hidden pages and stale frames cancel pending input', async () => {
  const h=setup({saved:savedProfile()});
  try {
    await h.camera.start(); await prepare(h);
    for (let i=0;i<3;i++) await h.frame(hand());
    for (let i=0;i<3;i++) await h.frame(hand(true));
    assert.equal(h.emitted.at(-1).phase,'down');
    await h.frame(null);
    assert.equal(h.emitted.at(-1).phase,'cancel');
    await h.frame(hand(true));
    assert.notEqual(h.emitted.at(-1).phase,'down','Closed-hand reentry must not resume the old press');
    h.env.document.hidden=true;
    h.env.document.dispatchEvent(new h.env.Event('visibilitychange'));
    const detected=h.metrics.detectCalls, published=h.emitted.length;
    await h.frame(hand());
    assert.equal(h.metrics.detectCalls,detected,'Hidden pages do not spend frames on inference');
    assert.equal(h.emitted.length,published);
    assert.ok(h.cancelled.some(reason => reason.includes('页面未显示')));
    h.env.document.hidden=false;
    await h.frame(hand());
    h.advance(400); h.watchdog();
    assert.equal(h.camera.state.handDetected,false);
    assert.ok(h.cancelled.some(reason => reason.includes('画面暂停')));
  } finally {h.close();}
});

test('camera disconnect reports the problem and destroy removes listeners and resources', async () => {
  const h=setup({saved:savedProfile()});
  try {
    await h.camera.start();
    h.track.dispatchEvent(new h.env.Event('ended'));
    assert.equal(h.camera.state.enabled,false);
    assert.match(h.camera.state.error,/摄像头已断开/);
    assert.equal(h.metrics.trackStops,1);
    assert.equal(h.metrics.detectorCloses,1);
    h.camera.destroy();
    const cancelled=h.cancelled.length;
    h.env.document.hidden=true;
    h.env.document.dispatchEvent(new h.env.Event('visibilitychange'));
    h.env.dispatchEvent(new h.env.KeyboardEvent('keydown',{key:' '}));
    assert.equal(h.cancelled.length,cancelled,'Destroyed camera mode leaves no event listeners');
    assert.equal(h.frames.size,0);
    assert.equal(h.intervals.size,0);
  } finally {h.close();}
});

test('an in-flight detector result cannot publish after camera mode closes', async () => {
  const gate=deferred();
  const h=setup({saved:savedProfile()});
  try {
    await h.camera.start(); await prepare(h);
    h.detector.detect=() => gate.promise;
    const processing=h.frame(hand());
    await flush();
    h.camera.stop();
    gate.resolve(resultFor(hand()));
    await processing;
    assert.equal(h.emitted.length,0);
    assert.equal(h.metrics.trackStops,1);
    assert.equal(h.metrics.detectorCloses,1);
    assert.equal(h.frames.size,0);
  } finally {h.close();}
});

test('a frame captured before recentering cannot reverse calibration time or close the camera', async () => {
  const gate=deferred(), h=setup();
  try {
    await h.camera.start(); await prepare(h);
    const originalDetect=h.detector.detect;
    h.detector.detect=() => gate.promise;
    const processing=h.frame(hand());
    await flush();
    h.advance(40);
    h.camera.recenter();
    assert.equal(h.camera.state.controlling,false);
    assert.equal(h.camera.state.calibrating,true);
    gate.resolve(resultFor(hand()));
    await processing;
    assert.equal(h.camera.state.enabled,true);
    assert.equal(h.camera.state.error,'');
    assert.equal(h.camera.state.calibrationProgress,0,'A pre-recenter image is not a fresh readiness sample');
    assert.equal(h.metrics.trackStops,0);
    assert.equal(h.emitted.length,0);
    h.detector.detect=originalDetect;
    await prepare(h);
  } finally {h.close();}
});

test('hiding the page interrupts partial automatic readiness before returning to control', async () => {
  const h=setup();
  try {
    await h.camera.start();
    for (let frame=0;frame<12;frame++) await h.frame(hand());
    assert.equal(h.camera.state.controlling,false);
    assert.ok(h.camera.state.calibrationProgress>0);
    h.env.document.hidden=true;
    h.env.document.dispatchEvent(new h.env.Event('visibilitychange'));
    h.env.document.hidden=false;
    h.env.document.dispatchEvent(new h.env.Event('visibilitychange'));
    for (let frame=0;frame<12;frame++) await h.frame(hand());
    assert.equal(h.camera.state.controlling,false,'Samples from before hiding must not complete the new window');
    assert.equal(h.emitted.length,0);
    await prepare(h);
  } finally {h.close();}
});

test('collapsing the preview keeps game control active and repeated start does not reopen media', async () => {
  const h=setup({saved:savedProfile()});
  try {
    await Promise.all([h.camera.start(),h.camera.start()]);
    assert.equal(h.metrics.mediaCalls,1);
    assert.equal(h.metrics.factoryCalls,1);
    await prepare(h);
    assert.equal(h.camera.state.previewVisible,false,'Automatic readiness folds the preview out of the play area');
    h.camera.togglePreview();
    await h.frame(hand());
    const draws=h.metrics.canvasClears, frames=h.emitted.length, detections=h.metrics.detectCalls;
    h.camera.togglePreview();
    assert.equal(h.camera.state.previewVisible,false);
    await h.frame(hand());
    assert.equal(h.metrics.canvasClears,draws,'Collapsed previews skip drawing');
    assert.equal(h.metrics.detectCalls,detections+1,'Collapsing does not pause recognition');
    assert.equal(h.emitted.length,frames+1);
    assert.equal(h.camera.state.controlling,true);
    h.camera.togglePreview(); await h.frame(hand());
    assert.equal(h.metrics.canvasClears,draws+1);
  } finally {h.close();}
});

test('default camera mode emits semantic navigation and one confirmation without any cursor packets',async()=>{
  const h=setup({controlStyle:null});
  try {
    assert.equal(h.camera.state.controlStyle,'remote');
    await h.camera.start();await prepare(h,handPose());
    for(let i=0;i<12;i++)await h.frame(handPose());
    assert.equal(h.remoteEvents.length,0,'Natural palm rest must not select digit five');
    for(let i=0;i<16;i++)await h.frame(handPose(5,{dx:.14}));
    assert.deepEqual(h.remoteEvents,[{type:'navigate',direction:'right'}]);
    assert.equal(h.camera.state.remotePhase,'return');
    for(let i=0;i<60;i++)await h.frame(handPose(5,{dx:.14}));
    assert.equal(h.remoteEvents.length,1,'Holding a displacement cannot scroll through targets');
    await h.frame(handPose());
    for(let i=0;i<16;i++)await h.frame(handPose(5,{dx:.14}));
    assert.equal(h.remoteEvents.length,1,'A brief center pass cannot unlock movement');
    for(let i=0;i<16;i++)await h.frame(handPose());
    assert.equal(h.camera.state.remotePhase,'ready');
    for(let i=0;i<12;i++)await h.frame(handPose(1,{pinch:true}));
    assert.equal(h.remoteEvents.filter(event=>event.type==='confirm').length,1);
    assert.equal(h.emitted.length,0);
    assert.equal(h.camera.state.remoteTarget,'测试目标');
    assert.equal(h.camera.state.remoteCount,5);
  }finally{h.close();}
});

test('numeric mode works with other fingers folded and mode changes reuse readiness without replaying pinches',async()=>{
  const h=setup({controlStyle:'remote'});
  try {
    await h.camera.start();await prepare(h,handPose());
    h.camera.setControlStyle('numbers');
    assert.equal(h.camera.state.controlling,true);
    assert.equal(h.camera.state.calibrating,false);
    for(let i=0;i<12;i++)await h.frame(handPose(1));
    assert.deepEqual(h.remoteEvents,[{type:'digit',number:1}]);
    for(let i=0;i<4;i++)await h.frame(handPose(1,{pinch:true}));
    assert.equal(h.remoteEvents.at(-1).type,'confirm');
    const count=h.remoteEvents.length;
    h.camera.setControlStyle('remote');
    for(let i=0;i<8;i++)await h.frame(handPose(1,{pinch:true}));
    assert.equal(h.remoteEvents.length,count);
    h.camera.setControlStyle('pointer');
    for(let i=0;i<4;i++)await h.frame(handPose());
    assert.ok(h.emitted.length>0);
    assert.equal(h.metrics.mediaCalls,1,'Switching input style must not reopen the camera');
  }finally{h.close();}
});

test('remote loss and scene transitions require release before another confirmation',async()=>{
  const h=setup({controlStyle:'remote'});
  try {
    await h.camera.start();await prepare(h,handPose());
    for(let i=0;i<4;i++)await h.frame(handPose());
    h.store.state.busy=true;
    for(let i=0;i<4;i++)await h.frame(handPose(1,{pinch:true}));
    h.store.state.busy=false;
    for(let i=0;i<4;i++)await h.frame(handPose(1,{pinch:true}));
    assert.equal(h.remoteEvents.length,0);
    for(let i=0;i<4;i++)await h.frame(handPose());
    for(let i=0;i<4;i++)await h.frame(handPose(1,{pinch:true}));
    assert.equal(h.remoteEvents.filter(e=>e.type==='confirm').length,1);
    await h.frame(null);
    for(let i=0;i<4;i++)await h.frame(handPose(1,{pinch:true}));
    h.store.state.helpOpen=true;
    for(let i=0;i<4;i++)await h.frame(handPose(1,{pinch:true}));
    assert.equal(h.remoteEvents.filter(e=>e.type==='confirm').length,1);
    assert.equal(h.emitted.length,0);
  }finally{h.close();}
});
