import { input } from '../../input.js';
import { FloatLayer } from '../float.js';
import { CharacterRig } from '../character-rig.js';
import { keywordFor } from '../../keywords.js';
const TONES={block:'calm',buff:'gold',debuff:'cold'};
export const EnemyLine={props:['store'],components:{FloatLayer,CharacterRig},
 computed:{enemies(){return this.store.enemies.value;}},
 methods:{selected(enemy){return this.store.state.target===enemy.id;},
 intentTone(enemy){return TONES[enemy.intent?.kind]||'';},
 hpPercentOf(enemy){return Math.max(0,Math.min(1,enemy.hp/Math.max(1,enemy.max_hp)))*100;},
 statusHelp(key){return keywordFor(key).text;},
 pick(enemy){if(enemy.alive)this.store.handleIntent(input.selectTarget(enemy.id));}},
 template:`      <section class="foes" data-input-group="enemies" :class="'count-' + enemies.length" :style="{'--foe-count':enemies.length}">
        <article
          class="foe"
          v-for="enemy in enemies"
          :key="enemy.id"
          :data-id="enemy.id"
          :data-enemy-id="enemy.id"
          :class="{ targeted: selected(enemy), dead: !enemy.alive }"
          role="button"
          tabindex="0"
          :aria-pressed="selected(enemy)"
          :aria-disabled="!enemy.alive"
          :aria-label="enemy.name + ' 生命 ' + enemy.hp + '/' + enemy.max_hp"
          @click="pick(enemy)"
        >
          <float-layer :store="store" :target="enemy.id" />
          <div class="rod" aria-hidden="true"></div>
          <div class="foe-paper">
            <div class="foe-name">{{ enemy.name }}</div>
            <div class="foe-hp">
              <span class="ink-bar slim"><i :style="{ '--fill': hpPercentOf(enemy) + '%' }"></i></span>
              <b class="num">{{ enemy.hp }}/{{ enemy.max_hp }}</b>
            </div>
            <div class="foe-art">
              <character-rig
                :store="store"
                :target="enemy.id"
                :src="store.assetUrl('enemy_' + enemy.def_id)"
                :alt="enemy.name"
                :dead="!enemy.alive"
              />
            </div>
            <div class="foe-intent" v-if="enemy.alive && enemy.intent && enemy.intent.label">
              <span class="talisman" :class="intentTone(enemy)">{{ enemy.intent.label }}</span>
            </div>
            <div class="foe-status">
              <span class="status ward" v-if="enemy.block">格挡 {{ enemy.block }}</span>
              <span class="status" v-for="status in enemy.statuses" :key="status.key" :title="statusHelp(status.key)">
                {{ status.label }} {{ status.amount }}
              </span>
            </div>
          </div>
          <div class="rod" aria-hidden="true"></div>
        </article>
      </section>`};
