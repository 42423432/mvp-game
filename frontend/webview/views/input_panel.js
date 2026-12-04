const modalOpen = store => store.state.pauseOpen || store.state.deckOpen || store.state.helpOpen || store.state.confirmEndTurn;
export const InputToolbar = {
  props:['store','camera'],
  computed:{modalOpen(){return modalOpen(this.store);},canPause(){return !['menu','victory','defeat'].includes(this.store.screen.value);}},
  template: `    <nav class="input-tools" :inert="modalOpen ? '' : null" data-input-group="tools" aria-label="操作工具">
      <button v-if="camera" class="ghost-btn" type="button" data-camera-toggle
              :aria-pressed="camera.state.enabled" @click="camera.state.enabled ? camera.stop() : camera.start()">
        {{ camera.state.loading ? '取消开启摄像头' : camera.state.enabled ? '关闭手势模式' : '开启手势模式' }}
      </button>
      <button class="ghost-btn" type="button" @click="store.openHelp()">操作帮助 [H]</button>
      <button class="ghost-btn" type="button" v-if="canPause" @click="store.openPause()">暂停</button>
      <button class="ghost-btn" type="button" data-scroll-direction="up" aria-label="向上翻页">↑ 翻页</button>
      <button class="ghost-btn" type="button" data-scroll-direction="down" aria-label="向下翻页">↓ 翻页</button>
      <span class="pointer-status" role="status">{{ camera && camera.state.controlling ? (camera.state.controlStyle === 'pointer' ? '手势光标' : camera.state.controlStyle === 'numbers' ? '数字选牌' : '遥控选择') : '键盘可用' }}</span>
    </nav>`,
};
export const SelectionBar = {
  props:['store'],
  computed:{selection(){return this.store.state.selection;},modalOpen(){return modalOpen(this.store);}},
  template: `    <aside v-if="selection" :inert="modalOpen ? '' : null" class="input-selection" aria-live="polite" data-input-group="selection">
      <span>已选：{{ selection.label }}</span>
      <span v-if="selection.targeted">选择敌人后确认</span>
      <button class="seal-btn" type="button" @click="store.commitSelection()">确认 [Enter]</button>
      <button class="ghost-btn" type="button" @click="store.cancelSelection()">取消 [Esc]</button>
    </aside>`,
};
export const InputDialogs = {props:['store'],template: `    <teleport to="body">
    <div v-if="store.state.confirmEndTurn" class="overlay input-dialog" role="dialog" aria-modal="true" aria-label="确认结束回合">
      <div class="overlay-card">
        <h2>结束当前回合？</h2>
        <p>剩余手牌将进入废牌堆，随后敌人行动。</p>
        <button class="seal-btn" type="button" data-confirm-end-turn @click="store.confirmEndTurn()">确认结束 [Enter]</button>
        <button class="ghost-btn" type="button" @click="store.state.confirmEndTurn = false">继续操作 [Esc]</button>
      </div>
    </div>
    <div v-if="store.state.helpOpen" class="overlay input-dialog" role="dialog" aria-modal="true" aria-label="键盘与手势操作帮助">
      <div class="overlay-card input-help">
        <header class="overlay-head"><h2>键盘与手势</h2><button class="ghost-btn" type="button" @click="store.closeHelp()">关闭 [Esc]</button></header>
        <p>Tab / Shift+Tab 切换区域 · 方向键在区域内移动 · Enter 确认 · Esc 逐层取消、返回或暂停。</p>
        <p>1–9 选中手牌或选项（等待确认） · T / Shift+T 换目标 · E 请求结束回合 · P 药水 · B 牌组 · H 帮助。</p>
        <p>出牌示例：2 选第二张牌 → T 选敌人 → Enter 打出。超过九张时用方向键继续选择。</p>
        <p>默认手势为遥控选择：左右移动手掌切换高亮目标，上下切换手牌、敌人、药水、工具与回合操作；移回中间停住。拇指食指捏合确认，松开后再操作，握拳可休息并重新定中心。</p>
        <p>数字选牌模式：竖起1–5根手指，停稳后选中对应手牌或选项；捏合才执行。确认后松手停稳复位，再换指选牌。超过5张时继续左右切换。需要指定目标的牌：选牌 → 上移到敌人 → 左右选敌人 → 捏合。</p>
        <p>点击顶部“开启手势模式”，允许摄像头后张开手掌停稳约一秒，自动开始。无需采集四角；想进一步调整时可点“精调捏合”，按提示张开、捏住即可。关闭模式会释放摄像头。</p>
        <p>遥控模式选中滑块后左右调整；长列表随焦点自动滚动。可切回光标模式，用捏合点击、拖牌或拖动滑块。丢手、切换页面后，先张开手指再继续。</p>
        <p>普通鼠标操作保持可用。首次按 Enter 开始游戏可同时启用声音。</p>
        <p class="pointer-status">{{ store.state.pointerReason }}</p>
      </div>
    </div>
    </teleport>`};
// Compatibility composition for embedders; the application shell places each part explicitly.
export const InputPanel={props:['store','camera'],components:{InputToolbar,SelectionBar,InputDialogs},
  template:'<input-toolbar :store="store" :camera="camera" /><selection-bar :store="store" /><input-dialogs :store="store" />'};
