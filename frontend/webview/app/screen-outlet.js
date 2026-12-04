import { input } from '../input.js';
import { CombatView } from '../views/combat.js';
import { ChoicesView } from '../views/choices.js';
import { MenuView } from '../views/menu.js';
import { GameoverView } from '../views/gameover.js';

export function screenComponent(store) {
  const screen=store.screen.value;
  if(screen==='menu')return 'MenuView';
  if(screen==='combat')return 'CombatView';
  if(screen==='victory'||screen==='defeat')return 'GameoverView';
  if(store.choices.value.length)return 'ChoicesView';
  return '';
}
export const ScreenOutlet={
  props:['store'],components:{CombatView,ChoicesView,MenuView,GameoverView},
  data(){return {renderError:false,revision:0};},
  computed:{component(){return screenComponent(this.store);},screen(){return this.store.screen.value;}},
  watch:{screen(){this.renderError=false;}},
  errorCaptured(){this.renderError=true;return false;},
  methods:{retry(){this.renderError=false;this.revision++;},
    continueRun(){const choice=this.store.choices.value.find(item=>item.enabled!==false);if(choice)this.store.handleIntent(input.chooseOption(choice.index));}},
  template:`
    <section v-if="renderError" class="stage center-fallback" role="alert">
      <div class="fallback"><span class="section-kicker">暂歇</span><h2>画面暂时未能展开</h2>
        <p>牌局仍保留在服务端，可以重新载入当前画面。</p>
        <button class="seal-btn" @click="retry">重载画面</button><button class="ghost-btn" @click="store.toMenu()">回菜单</button></div>
    </section>
    <component v-else-if="component" :is="component" :key="component + revision" :store="store" />
    <section v-else class="stage center-fallback">
      <div class="fallback"><span class="section-kicker">入渊</span><h2>{{ screen === 'boot' ? '正在连接牌局' : '等待下一段旅程' }}</h2>
        <p>{{ store.state.error || '请确认 Python 游戏服务正在运行。' }}</p>
        <button v-if="store.choices.value.length" class="seal-btn" @click="continueRun">继续</button>
        <button class="ghost-btn" @click="store.toMenu()">回菜单</button></div>
    </section>`,
};
