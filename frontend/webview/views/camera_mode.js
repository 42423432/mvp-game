// A compact in-game camera panel. The controller owns capture, calibration and control.
// Keep video/canvas mounted while hidden so collapsing the preview never restarts the camera.
export const CameraModePanel = {
  props: ["camera"],
  computed: {
    state() { return this.camera.state; },
    visible() { return this.state.enabled || this.state.loading || Boolean(this.state.error); },
    progress() { return Math.max(0, Math.min(100, Number(this.state.calibrationProgress) || 0)); },
    modeLabel() {
      if (this.state.loading) return "准备中";
      if (this.state.controlling) return "控制中";
      if (this.state.calibrating) return this.state.calibrationKind === 'center' ? '自动准备' : '精调中';
      return "仅检测";
    },
    fps() { return Math.max(0, Number(this.state.fps) || 0).toFixed(0); },
    inferenceMs() { return Math.max(0, Number(this.state.inferenceMs) || 0).toFixed(0); },
    steeringLabel() {
      const direction={left:'左',right:'右',up:'上',down:'下'}[this.state.remoteDirection] || '';
      return this.state.remotePhase==='return' ? '回到中框，停稳后再移动' :
        this.state.remotePhase==='candidate' ? '向'+direction+'停稳，即将切换一项' :
        this.state.remotePhase==='ready' ? '可以移动，或捏合确认' : '张开手掌，先停稳';
    },
    steeringPoint() {
      const offset=this.state.remoteOffset || [0,0];
      const position=value=>50+Math.max(-1.5,Math.min(1.5,Number(value)||0))*26;
      return {left:position(offset[0])+'%',top:position(offset[1])+'%'};
    },
    steeringProgress() { return Math.max(0,Math.min(100,(Number(this.state.remoteProgress)||0)*100)); },
  },
  mounted() {
    this.camera.attach(this.$refs.video, this.$refs.canvas);
  },
  beforeUnmount() {
    this.camera.attach(null, null);
  },
  template: `
    <section v-show="visible" class="camera-mode-panel" :class="{ 'is-controlling': state.controlling, 'is-collapsed': !state.previewVisible }"
             data-input-group="camera" aria-label="摄像头手势模式">
      <header class="camera-mode-head">
        <h2>手势模式 <span class="camera-mode-badge">{{ modeLabel }}</span></h2>
        <button class="ghost-btn camera-mode-stop" type="button" @click="camera.stop()" data-camera-stop aria-label="关闭摄像头与手势模式">关闭摄像头</button>
      </header>
      <p class="camera-mode-status" role="status">{{ state.status || '等待摄像头画面' }}</p>
      <p v-if="state.error" class="camera-mode-error" role="alert">{{ state.error }}</p>
      <div v-if="state.enabled && !state.loading" class="camera-control-styles" role="group" aria-label="手势操作方式">
        <button type="button" :aria-pressed="state.controlStyle === 'remote'" @click="camera.setControlStyle('remote')" data-camera-style="remote">单步遥控</button>
        <button type="button" :aria-pressed="state.controlStyle === 'numbers'" @click="camera.setControlStyle('numbers')" data-camera-style="numbers">数字选牌</button>
        <button type="button" :aria-pressed="state.controlStyle === 'pointer'" @click="camera.setControlStyle('pointer')" data-camera-style="pointer">光标</button>
      </div>
      <div v-if="state.controlling && state.controlStyle !== 'pointer'" class="camera-remote-target" aria-live="polite">
        <small>{{ state.remoteArea || '等待目标' }} <span v-if="state.remoteCount">{{ state.remoteIndex }} / {{ state.remoteCount }}</span>
          <span v-if="state.controlStyle === 'numbers' && state.handNumber"> · {{ state.handNumber }} 指</span></small>
        <strong>{{ state.remoteTarget || '张开拇指和食指后开始' }}</strong>
        <span>捏合确认 · 每次移动后需回中</span>
      </div>
      <div v-if="state.controlling && state.controlStyle !== 'pointer'" class="camera-steering" :data-remote-phase="state.remotePhase">
        <div class="camera-steering-map" aria-hidden="true">
          <span class="camera-steering-center"></span>
          <span class="camera-steering-dot" :style="steeringPoint"></span>
        </div>
        <div class="camera-steering-copy">
          <strong>{{ steeringLabel }}</strong>
          <progress max="100" :value="steeringProgress" aria-label="方向停稳或回中进度"></progress>
          <small>每次只走一步；保持偏移不会连跳</small>
        </div>
      </div>
      <div class="camera-mode-bar">
        <span v-if="state.enabled && !state.loading" class="camera-mode-hand" :class="{ found: state.handDetected }">
          {{ state.handDetected ? (state.pinched ? '捏合中' : '已找到手') : '请将手放入画面' }}
        </span>
        <button class="camera-mode-preview-toggle" type="button" @click="camera.togglePreview()"
                :aria-expanded="state.previewVisible" aria-controls="camera-mode-preview">
          {{ state.previewVisible ? '收起预览' : '展开预览' }}
        </button>
      </div>
      <div id="camera-mode-preview" class="camera-mode-preview" v-show="state.previewVisible">
        <video ref="video" autoplay muted playsinline aria-label="镜像摄像头预览"></video>
        <canvas ref="canvas" aria-hidden="true"></canvas>
        <span class="camera-mode-preview-note" v-if="state.loading">正在准备画面…</span>
        <span class="camera-mode-metrics" v-if="state.enabled && !state.loading">{{ fps }} 帧/秒 · {{ inferenceMs }} 毫秒</span>
      </div>
      <div class="camera-mode-calibration" v-if="state.enabled && !state.loading">
        <template v-if="state.calibrating">
          <p class="camera-mode-prompt">{{ state.calibrationPrompt }}</p>
          <progress class="camera-mode-progress" max="100" :value="progress" aria-label="手势自动准备进度"></progress>
          <p v-if="state.calibrationKind === 'center'" class="camera-mode-hint">张开手掌，停稳约一秒，自动开始。</p>
          <button v-else-if="state.calibrated" class="ghost-btn" type="button" @click="camera.startControl()" data-camera-skip>跳过精调，继续控制</button>
        </template>
        <template v-else>
          <button v-if="state.calibrated" class="camera-mode-main" :class="state.controlling ? 'ghost-btn' : 'seal-btn'" type="button"
                  @click="state.controlling ? camera.pauseControl() : camera.startControl()" data-camera-control>
            {{ state.controlling ? '暂停控制' : '继续控制' }}
          </button>
          <div class="camera-mode-secondary">
            <button class="ghost-btn" type="button" @click="camera.recenter()" data-camera-recenter>重新定位</button>
            <button class="ghost-btn" type="button" @click="camera.beginCalibration()" data-camera-calibrate>精调捏合</button>
          </div>
          <p class="camera-mode-hint" v-if="state.controlStyle === 'remote'">张掌左右偏移换目标，上下偏移换区域。每次只走一步，回中停稳再移动；捏合确认，握拳休息。</p>
          <p class="camera-mode-hint" v-else-if="state.controlStyle === 'numbers'">1–5指停稳选牌，捏合确认。确认后松手停稳复位，再换指选牌。左右可选第6张以后，上移选敌人。</p>
          <p class="camera-mode-hint" v-else>捏合时锁住光标，明显移动手掌后拖动。</p>
        </template>
      </div>
      <button v-if="state.error && !state.enabled && !state.loading" class="ghost-btn camera-mode-retry" type="button" @click="camera.start()">重试开启摄像头</button>
      <p class="camera-mode-privacy">仅用于当前游戏，不保存摄像头画面。</p>
    </section>
  `,
};
