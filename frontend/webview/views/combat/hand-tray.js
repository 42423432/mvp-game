import { input } from '../../input.js';
import { GameCard } from '../../components/game-card.js';
export const HandTray={props:['store'],components:{GameCard},
 computed:{session(){return this.store.session.value;},hand(){return this.store.hand.value;},
 emptyPotionSlots(){return Math.max(0,3-(this.session.potions||[]).length);}},
 methods:{slotStyle(index){return {'--i':index,zIndex:10+index};},
 play(card){this.store.handleIntent(input.playCard(card.uid));},
 drink(potion){this.store.handleIntent(input.usePotion(potion.index));},
 endTurn(){this.store.handleIntent(input.endTurn());}},
 template:`    <footer class="hand-area">
      <div class="hand-heading"><div><span class="section-kicker">手札</span><h2>你的手牌 <span class="num">{{ hand.length }}</span></h2></div>
        <p>{{ store.state.browserGestureActive ? '左右换牌 · 上移选敌 · 捏合确认' : '点击出牌 · 数字选牌 · Enter确认' }}</p></div>
      <div class="potions" data-input-group="potions">
        <button
          class="potion"
          type="button"
          v-for="item in session.potions"
          :key="item.index"
          :data-potion-index="item.index"
          :class="{ 'input-selected': store.state.selection && store.state.selection.kind === 'potion' && store.state.selection.index === item.index }"
          :disabled="!item.usable"
          :aria-label="'使用药水 ' + item.name"
          :title="item.desc"
          @click="drink(item)"
        >
          <span class="dot"></span>
          <span>{{ item.name }}</span>
        </button>
        <div class="potion empty" v-for="slot in emptyPotionSlots" :key="'empty' + slot"><span>空槽</span></div>
      </div>

      <div class="hand" data-input-group="hand" :class="{ 'hand-many': hand.length > 5 }" :style="{ '--n': hand.length }">
        <div class="card-slot" v-for="(card, index) in hand" :key="card.uid" :style="slotStyle(index)">
          <game-card :card="card" :index="index" :selected="store.state.gestureSelected === card.uid"
            :asset-url="store.assetUrl" @play="play" />
        </div>
      </div>

      <div class="hand-right" data-input-group="actions">
        
        <button class="seal-btn tall" type="button" @click="endTurn">终回合</button>
        <div class="key-hint">1–9 选牌 · Enter 确认 · E 结束回合</div>
        
      </div>
    </footer>`};
