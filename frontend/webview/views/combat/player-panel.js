import { FloatLayer } from '../float.js';
import { CharacterRig } from '../character-rig.js';
import { keywordFor } from '../../keywords.js';
import {PLAYER_PORTRAIT} from '../../portraits.js';
export const PlayerPanel={props:['store'],components:{FloatLayer,CharacterRig},
 computed:{portrait(){return PLAYER_PORTRAIT;},session(){return this.store.session.value;},combat(){return this.store.combat.value;},
 hpPercent(){return Math.max(0,Math.min(1,this.session.hp/Math.max(1,this.session.max_hp)))*100;},
 energySlots(){return Array.from({length:Math.max(0,Number(this.combat.max_energy)||0)},(_,i)=>i+1);}},
 methods:{statusHelp(key){return keywordFor(key).text;}},template:`      <section class="hero-side">
        <div class="enso" aria-hidden="true"></div>
        <div class="lantern" aria-hidden="true"></div>
        <float-layer :store="store" target="player" />
        <character-rig :store="store" target="player" :src="portrait.src" :fallback="portrait.fallback" :alt="portrait.name" :width="128" />
        <div class="hero-name">{{ portrait.name }}</div>

        <div class="hero-stats">
          <div class="stat">
            <span class="stat-k">命</span>
            <span class="ink-bar hp"><i :style="{ '--fill': hpPercent + '%' }"></i></span>
            <span class="stat-n">{{ session.hp }}/{{ session.max_hp }}</span>
          </div>
          <div class="stat">
            <span class="stat-k">势</span>
            <span class="drops">
              <i v-for="slot in energySlots" :key="slot" :class="{ full: slot <= combat.energy }"></i>
            </span>
            <span class="stat-n">{{ combat.energy }}/{{ combat.max_energy }}</span>
          </div>
          <div class="statuses" v-if="combat.block || (combat.statuses && combat.statuses.length)">
            <span class="status ward" v-if="combat.block">格挡 {{ combat.block }}</span>
            <span class="status" v-for="status in combat.statuses" :key="status.key" :title="statusHelp(status.key)">
              {{ status.label }} {{ status.amount }}
            </span>
          </div>
        </div>

        <div class="piles">
          <button class="pile" type="button" @click="store.openDeck('draw')">抽牌 <b class="num">{{ combat.piles.draw }}</b></button>
          <button class="pile" type="button" @click="store.openDeck('discard')">废牌 <b class="num">{{ combat.piles.discard }}</b></button>
          <button class="pile" type="button" @click="store.openDeck('exhaust')">消耗 <b class="num">{{ combat.piles.exhaust }}</b></button>
        </div>
      </section>`};
