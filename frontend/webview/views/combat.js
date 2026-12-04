// Screen coordinator: components render DTOs; all actions pass through store intents.
import { PlayerPanel } from './combat/player-panel.js';
import { EnemyLine } from './combat/enemy-line.js';
import { HandTray } from './combat/hand-tray.js';
import { LogRibbon } from './log.js';
import { FxLayer } from './fx-layer.js';
import { RunHud,StageBackdrop } from './chrome.js';
export const CombatView={
 props:['store'],components:{PlayerPanel,EnemyLine,HandTray,LogRibbon,FxLayer,RunHud,StageBackdrop},
 computed:{combat(){return this.store.combat.value;},
 target(){return this.store.enemies.value.find(enemy=>enemy.id===this.store.state.target);},
 detail(){return `第 ${this.combat?.turn||1} 回合`;},
 selected(){return this.store.state.selection;}},
 template:`
 <div class="stage combat-stage" :class="{'is-busy':store.state.busy,'is-shaking':store.state.shake}">
   <stage-backdrop /><run-hud :store="store" title="战斗" :detail="detail" />
   <div class="field battle-field"><player-panel :store="store" /><enemy-line :store="store" /></div>
   <div class="combat-context">
     <div class="target-hint" role="status"><span>当前目标</span><b>{{ target?.name || '未选择' }}</b>
       <span v-if="target?.intent?.label">{{ target.intent.label }}</span></div>
     <p class="combat-message" :class="{'is-error':store.state.error}" role="status">{{ store.state.error || (selected ? '已选：' + selected.label + ' · 选择目标后确认' : '选择手牌，展开这一回合') }}</p>
     <details class="battle-log"><summary>战报 <span class="num">{{ store.state.log.length }}</span></summary><log-ribbon :store="store" :limit="12" /></details>
   </div>
   <hand-tray :store="store" /><fx-layer :store="store" />
   <div class="showcase" v-if="store.state.showcase" aria-hidden="true"><img :src="store.assetUrl(store.state.showcase.art)" alt="" :style="{animationDuration:store.state.showcaseMs+'ms'}" /></div>
 </div>`};
