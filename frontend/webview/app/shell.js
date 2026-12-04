import { ScreenOutlet } from './screen-outlet.js';
import { InputToolbar,SelectionBar,InputDialogs } from '../views/input_panel.js';
import { CameraModePanel } from '../views/camera_mode.js';
import { PauseView } from '../views/pause.js';
import { BossIntro,FloorVeil,ReshuffleVeil,TurnBanner } from '../views/chrome.js';

export const AppShell={
  props:['store','camera'],
  components:{ScreenOutlet,InputToolbar,SelectionBar,InputDialogs,CameraModePanel,PauseView,BossIntro,FloorVeil,ReshuffleVeil,TurnBanner},
  computed:{
    modalOpen(){return this.store.state.pauseOpen||this.store.state.deckOpen||this.store.state.helpOpen||this.store.state.confirmEndTurn;},
    dockOpen(){return this.camera.state.enabled||this.camera.state.loading||Boolean(this.camera.state.error);},
    inputLabel(){return this.camera.state.controlling ? ({remote:'遥控选择',numbers:'数字选牌',pointer:'手势光标'}[this.camera.state.controlStyle]) : '鼠标 / 键盘';},
  },
  template:`
    <div class="game-shell" :data-screen="store.screen.value" :class="{'has-input-dock':dockOpen}">
      <a class="skip-link" href="#game-main">跳到游戏</a>
      <header class="app-header" :inert="modalOpen ? '' : null">
        <div class="app-brand"><span class="app-seal" aria-hidden="true">渊</span><span>墨渊<small>CARD DEPTHS</small></span></div>
        <input-toolbar :store="store" :camera="camera" />
      </header>
      <div class="game-workspace">
        <main id="game-main" class="game-main" tabindex="-1" :inert="modalOpen ? '' : null" aria-label="游戏主画面"><screen-outlet :store="store" /></main>
        <aside class="game-dock" v-show="dockOpen" :inert="modalOpen ? '' : null" aria-label="手势控制台"><camera-mode-panel :camera="camera" /></aside>
      </div>
      <footer class="session-bar" :inert="modalOpen ? '' : null">
        <selection-bar :store="store" />
        <div class="session-status"><span class="status-dot" :class="{'is-busy':store.state.busy}"></span>
          <span role="status">{{ store.state.busy ? '正在处理操作' : inputLabel }}</span><span class="session-shortcut">H 操作说明</span></div>
      </footer>
      <pause-view v-if="store.state.pauseOpen" :store="store" /><input-dialogs :store="store" />
      <floor-veil :store="store" /><boss-intro :store="store" /><turn-banner :store="store" /><reshuffle-veil :store="store" />
      <div class="banner" v-if="store.state.banner">{{ store.state.banner }}</div>
      <div class="recovery-notice" role="alert" v-if="store.state.needsRecovery && !modalOpen"><span>连接已中断，请先同步牌局再继续。</span>
        <button class="ghost-btn" :disabled="store.state.busy" @click="store.recover()">重新同步</button></div>
      <button class="other-tab" v-if="store.state.otherTab && !modalOpen" @click="store.clearOtherTab()">另一个标签页也在操作这局，点此关闭提示</button>
    </div>`,
};
