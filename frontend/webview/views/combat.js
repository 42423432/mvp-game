// 战斗屏：读 ViewModel，发意图，自己不拥有任何规则。
//
// 构图：左「孤影」（円相 + 顶光 + 墨条命/墨滴势），中「敌阵」（挂轴 + 木杆 + 符纸意图），
// 右「战报」，下「手札」（和纸卡 + 朱砂费用印）。
import { input } from "../input.js";
import { FloatLayer } from "./float.js";
import { LogRibbon } from "./log.js";
import { DeckPanel } from "./deck.js";
import { FxLayer } from "./fx-layer.js";
import { CharacterRig } from "./character-rig.js";
import { RunHud, StageBackdrop } from "./chrome.js";
import { keywordFor } from "../keywords.js";

const INTENT_TONE = {
  attack: "",
  attack_multi: "",
  composite: "",
  block: "calm",
  buff: "gold",
  debuff: "cold",
};

export const CombatView = {
  props: ["store"],
  components: { FloatLayer, LogRibbon, DeckPanel, FxLayer, CharacterRig, RunHud, StageBackdrop },
  computed: {
    session() {
      return this.store.session.value;
    },
    combat() {
      return this.store.combat.value;
    },
    enemies() {
      return this.store.enemies.value;
    },
    hand() {
      return this.store.hand.value;
    },
    target() {
      return this.store.state.target;
    },
    targetName() {
      const found = this.enemies.find((enemy) => enemy.id === this.target);
      return found ? found.name : "未选择";
    },
    hpPercent() {
      return Math.max(0, Math.min(1, this.session.hp / Math.max(1, this.session.max_hp))) * 100;
    },
    energySlots() {
      const max = Math.max(0, Number(this.combat.max_energy) || 0);
      return Array.from({ length: max }, (_, index) => index + 1);
    },
    emptyPotionSlots() {
      return Math.max(0, 3 - (this.session.potions || []).length);
    },
    detail() {
      if (!this.combat) return "";
      return `第 ${this.combat.turn} 回合`;
    },
  },
  methods: {
    body(card) {
      return this.store.assetUrl("card_body_" + card.kind);
    },
    frame(card) {
      return this.store.assetUrl("card_frame_" + card.frameRarity);
    },
    glyph(card) {
      return this.store.assetUrl("icon_" + card.kindIcon);
    },
    art(card) {
      // A card may bring its own illustration (the DTO only carries it when the def has one).
      return this.store.assetUrl(card.art || "card_art_" + card.kind);
    },
    intentTone(enemy) {
      const kind = (enemy.intent && enemy.intent.kind) || "attack";
      return INTENT_TONE[kind] || "";
    },
    hpPercentOf(enemy) {
      return Math.max(0, Math.min(1, enemy.hp / Math.max(1, enemy.max_hp))) * 100;
    },
    statusHelp(key) {
      return keywordFor(key).text;
    },
    selected(enemy) {
      return this.target === enemy.id;
    },
    // Cards are laid out as a hand: outer slots rotate outwards and sit lower.
    slotStyle(index) {
      const total = this.hand.length || 1;
      const offset = index - (total - 1) / 2;
      return {
        "--i": offset,
        zIndex: 10 + index,
      };
    },
    play(card, event) {
      if (!this.store.state.busy) this.flight(card, event && event.currentTarget);
      this.store.handleIntent(input.playCard(card.uid));
    },
    // 出牌读作一次挥笔：卡面化成一笔墨痕飞向目标（替代原来那块灰色残影）。
    flight(card, source) {
      if (!source || typeof source.getBoundingClientRect !== "function") return;
      if (this.store.state.settings.reducedMotion) return;
      const from = source.getBoundingClientRect();
      if (!from.width) return;

      const enemy = card.targeted ? document.querySelector(".foe.targeted .foe-art") : null;
      const to = enemy ? enemy.getBoundingClientRect() : null;

      const slash = document.createElement("div");
      slash.className = "ink-slash";
      const sx = from.left + from.width / 2;
      const sy = from.top + from.height / 2;
      const tx = to ? to.left + to.width / 2 : sx;
      const ty = to ? to.top + to.height / 2 : sy - 220;
      const angle = (Math.atan2(ty - sy, tx - sx) * 180) / Math.PI;

      slash.style.left = "0px";
      slash.style.top = "0px";
      slash.style.setProperty("--fx", `${sx}px`);
      slash.style.setProperty("--fy", `${sy}px`);
      slash.style.setProperty("--tx", `${tx}px`);
      slash.style.setProperty("--ty", `${ty}px`);
      slash.style.setProperty("--rot", `${angle.toFixed(1)}deg`);
      document.body.appendChild(slash);
      window.setTimeout(() => slash.remove(), 420);
    },
    pick(enemy) {
      if (!enemy.alive) return;
      this.store.handleIntent(input.selectTarget(enemy.id));
    },
    drink(potion) {
      this.store.handleIntent(input.usePotion(potion.index));
    },
    endTurn() {
      this.store.handleIntent(input.endTurn());
    },
  },
  template: `
  <div class="stage combat-stage" :class="{ 'is-busy': store.state.busy, 'is-shaking': store.state.shake }">
    <stage-backdrop />

    <run-hud :store="store" title="战斗" :detail="detail" />

    <main class="field">
      <section class="hero-side">
        <div class="enso" aria-hidden="true"></div>
        <div class="lantern" aria-hidden="true"></div>
        <float-layer :store="store" target="player" />
        <character-rig :store="store" target="player" :src="store.assetUrl('player_hero')" alt="挑战者" :width="128" />
        <div class="hero-name">挑战者</div>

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
      </section>

      <section class="foes" :class="'count-' + enemies.length">
        <article
          class="foe"
          v-for="enemy in enemies"
          :key="enemy.id"
          :data-id="enemy.id"
          :class="{ targeted: selected(enemy), dead: !enemy.alive }"
          role="button"
          tabindex="0"
          :aria-pressed="selected(enemy)"
          :aria-label="enemy.name + ' 生命 ' + enemy.hp + '/' + enemy.max_hp"
          @click="pick(enemy)"
          @keydown.enter.prevent="pick(enemy)"
          @keydown.space.prevent="pick(enemy)"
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
      </section>

      <aside class="battle-log">
        <div class="log-title">战报</div>
        <log-ribbon :store="store" :limit="12" />
      </aside>
    </main>

    <footer class="hand-area">
      <div class="potions">
        <button
          class="potion"
          type="button"
          v-for="item in session.potions"
          :key="item.index"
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

      <div class="hand" :style="{ '--n': hand.length }">
        <div class="card-slot" v-for="(card, index) in hand" :key="card.uid" :style="slotStyle(index)">
          <button
            class="hand-card"
            type="button"
            :class="[card.kind, { unplayable: !card.playable, photo: card.art }]"
            :aria-label="card.name + ' 费用 ' + card.cost + ' ' + card.desc"
            :title="card.flavor || card.desc"
            @click="play(card, $event)"
          >
            <span class="cost num">{{ card.cost }}</span>
            <span class="art" :style="{ backgroundImage: 'url(' + art(card) + ')' }"></span>
            <span class="cname">{{ card.name }}</span>
            <span class="cdesc">{{ card.desc }}</span>
            <span class="ckind">{{ card.kindLabel.slice(0, 1) }}</span>
            <span class="blocked" v-if="!card.playable">能量不足</span>
          </button>
        </div>
      </div>

      <div class="hand-right">
        <div class="target-hint">目标 · <b>{{ targetName }}</b></div>
        <button class="seal-btn tall" type="button" @click="endTurn">终回合</button>
        <div class="key-hint">[E] 结束回合 · 1-9 出牌</div>
        <div class="error" v-if="store.state.error">{{ store.state.error }}</div>
      </div>
    </footer>

    <fx-layer :store="store" />
  </div>
  `,
};
