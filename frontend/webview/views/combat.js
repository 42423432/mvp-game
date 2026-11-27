// Combat screen: reads the ViewModel, emits intents, owns no rules.
import { input } from "../input.js";
import { FloatLayer } from "./float.js";
import { LogRibbon } from "./log.js";
import { DeckPanel } from "./deck.js";
import { keywordFor } from "../keywords.js";

export const CombatView = {
  props: ["store"],
  components: { FloatLayer, LogRibbon, DeckPanel },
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
    hpPercent() {
      return Math.max(0, Math.min(1, this.session.hp / Math.max(1, this.session.max_hp))) * 100;
    },
    emptySlots() {
      return Math.max(0, 3 - (this.session.potions || []).length);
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
      return this.store.assetUrl(card.art || ("card_art_" + card.kind));
    },
    intentIcon(enemy) {
      const kind = (enemy.intent && enemy.intent.kind) || "attack";
      const map = { attack: "attack", attack_multi: "attack_multi", block: "block", debuff: "debuff", buff: "buff" };
      return this.store.assetUrl("icon_" + (map[kind] || "attack"));
    },
    hostile(enemy) {
      const kind = (enemy.intent && enemy.intent.kind) || "";
      return kind === "attack" || kind === "attack_multi" || kind === "composite";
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
        "--rot": `${offset * 2.6}deg`,
        "--lift": `${Math.abs(offset) * 7}px`,
        zIndex: 10 + index,
        marginLeft: index === 0 ? "0" : "-24px",
      };
    },
    play(card, event) {
      if (!this.store.state.busy) this.flight(card, event && event.currentTarget);
      this.store.handleIntent(input.playCard(card.uid));
    },
    // A thrown card reads as an action; without it the card simply vanishes.
    flight(card, source) {
      if (!source || typeof source.getBoundingClientRect !== "function") return;
      const from = source.getBoundingClientRect();
      if (!from.width) return;

      const enemy = card.targeted ? document.querySelector(".enemy.targeted") : null;
      const to = enemy ? enemy.getBoundingClientRect() : null;

      const ghost = document.createElement("div");
      ghost.className = "card-ghost";
      ghost.style.left = from.left + "px";
      ghost.style.top = from.top + "px";
      ghost.style.width = from.width + "px";
      ghost.style.height = from.height + "px";
      ghost.style.backgroundImage = `url(${this.store.assetUrl("card_body_" + card.kind)})`;
      document.body.appendChild(ghost);

      const dx = to ? to.left + to.width / 2 - (from.left + from.width / 2) : 0;
      const dy = to ? to.top + to.height / 2 - (from.top + from.height / 2) : -180;
      const scale = to ? 0.34 : 0.82;

      requestAnimationFrame(() => {
        ghost.style.transform = `translate(${dx}px, ${dy}px) scale(${scale})`;
        ghost.style.opacity = "0.12";
      });
      window.setTimeout(() => ghost.remove(), 400);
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
  <div class="stage" :class="{ 'is-busy': store.state.busy, 'is-shaking': store.state.shake }">
    <div class="bg-vignette" aria-hidden="true"></div>
    <div class="bg-dust" aria-hidden="true"></div>
    <div class="bg-runes" aria-hidden="true"></div>

    <header class="hud">
      <div class="hud-left">
        <div class="title">战斗</div>
        <div class="subtitle">
          {{ session.mode }} · 第 {{ session.floor }}/{{ session.floors_total }} 层 ·
          第 {{ combat.turn }} 回合 · 种子 {{ session.seed }}
        </div>
      </div>

      <div class="hud-hp">
        <div class="hp-label"><span>生命</span><span class="num">{{ session.hp }}/{{ session.max_hp }}</span></div>
        <div class="bar"><i :style="{ '--fill': hpPercent + '%' }"></i><span class="ticks" aria-hidden="true"></span></div>
      </div>

      <div class="hud-right">
        <div class="gold-chip">
          <img :src="store.assetUrl('icon_coin')" alt="">
          <span class="num">{{ session.gold }}</span>
        </div>
        <div class="relic-row">
          <span class="relic" v-for="relic in session.relics" :key="relic.id" :title="relic.desc">{{ relic.name }}</span>
        </div>
        <deck-panel :store="store" />
      </div>
    </header>

    <main class="field">
      <section class="energy">
        <div class="orb" :style="{ backgroundImage: 'url(' + store.assetUrl('energy_orb') + ')' }">
          <span class="orb-num">{{ combat.energy }}/{{ combat.max_energy }}</span>
        </div>
        <div class="orb-label">能量</div>
        <div class="piles" :class="{ 'is-shuffling': store.state.shuffling }">
          <button class="pile-row" type="button" @click="store.openDeck('draw')">抽牌堆 <b class="num">{{ combat.piles.draw }}</b></button>
          <button class="pile-row" type="button" @click="store.openDeck('discard')">废牌堆 <b class="num">{{ combat.piles.discard }}</b></button>
          <button class="pile-row" type="button" @click="store.openDeck('exhaust')">消耗堆 <b class="num">{{ combat.piles.exhaust }}</b></button>
        </div>
        <div class="player-chips" v-if="combat.statuses && combat.statuses.length">
          <span class="chip" v-for="status in combat.statuses" :key="status.key" :title="statusHelp(status.key)">
            {{ status.label }} {{ status.amount }}
          </span>
        </div>
        <div class="hero-wrap">
          <float-layer :store="store" target="player" />
          <img class="hero" :src="store.assetUrl('player_hero')" alt="挑战者">
        </div>
      </section>

      <section class="enemies" :class="'count-' + enemies.length">
        <article
          class="enemy"
          v-for="(enemy, index) in enemies"
          :key="enemy.id"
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
          <div class="enemy-name">{{ enemy.name }}</div>
          <div class="enemy-hp">
            <div class="bar"><i :style="{ '--fill': hpPercentOf(enemy) + '%' }"></i><span class="num">{{ enemy.hp }}/{{ enemy.max_hp }}</span></div>
          </div>
          <div class="enemy-figure" :style="{ animationDelay: (index * 0.45) + 's' }">
            <img class="portrait" :src="store.assetUrl('enemy_' + enemy.def_id)" :alt="enemy.name">
          </div>
          <div class="intent" :class="{ hostile: hostile(enemy) }" v-if="enemy.alive && enemy.intent && enemy.intent.label">
            <img :src="intentIcon(enemy)" alt="">
            <span>{{ enemy.intent.label }}</span>
          </div>
          <div class="chips">
            <span class="chip" v-if="enemy.block">格挡 {{ enemy.block }}</span>
            <span class="chip" v-for="status in enemy.statuses" :key="status.key" :title="statusHelp(status.key)">{{ status.label }} {{ status.amount }}</span>
          </div>
        </article>
      </section>

      <aside class="log-dock">
        <log-ribbon :store="store" :limit="7" />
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
          <img :src="store.assetUrl('icon_potion')" alt="">
          <span>{{ item.name }}</span>
        </button>
        <div class="potion empty" v-for="slot in emptySlots" :key="'empty' + slot">
          <img :src="store.assetUrl('icon_potion')" alt="">
          <span>空槽</span>
        </div>
      </div>

      <div class="hand" :style="{ '--n': hand.length }">
        <div class="card-slot" v-for="(card, index) in hand" :key="card.uid" :style="slotStyle(index)">
          <button
            class="card"
            type="button"
            :class="[card.kind, { unplayable: !card.playable, 'gesture-selected': store.state.gestureSelected === card.uid }]"
            :style="{ backgroundImage: 'url(' + body(card) + ')' }"
            :aria-label="card.name + ' 费用 ' + card.cost + ' ' + card.desc"
            :title="card.flavor || card.desc"
            @click="play(card, $event)"
          >
            <span class="glow" v-if="card.glow" :style="{ backgroundImage: 'url(' + store.assetUrl('card_glow_' + card.glow) + ')' }"></span>
            <span class="frame" :style="{ backgroundImage: 'url(' + frame(card) + ')' }"></span>
            <span class="art" :style="{ backgroundImage: 'url(' + art(card) + ')' }"></span>
            <span class="gem num">{{ card.cost }}</span>
            <span class="kind-glyph" :style="{ backgroundImage: 'url(' + glyph(card) + ')' }"></span>
            <span class="name">{{ card.name }}</span>
            <span class="desc">{{ card.desc }}</span>
            <span class="foot"><span>{{ card.kindLabel }}</span><span>[{{ index + 1 }}]</span></span>
            <span class="blocked" v-if="!card.playable">能量不足</span>
          </button>
        </div>
      </div>

      <div class="gesture-legend" aria-label="手势方案">
        <b>手势</b>
        <span>1–5 选牌</span>
        <span>← → 换目标</span>
        <span>竖拇指 确认</span>
        <span>摆手 结束回合</span>
        <span>拇指向下 取消</span>
        <span>握拳 暂停</span>
        <span class="gesture-live" :class="{ on: store.state.gestureConnected }">
          {{ store.state.gestureConnected ? '手势已连接' : '手势未连接' }}
        </span>
        <span v-if="store.state.gestureSelectedName">已选：{{ store.state.gestureSelectedName }}</span>
        <span v-if="store.state.gesturePotionMode">药水模式</span>
      </div>

      <div class="actions">
        <button class="btn primary" type="button" @click="endTurn">结束回合 [E]</button>
        <div class="hint" v-if="target">目标：{{ (enemies.find(e => e.id === target) || {}).name }}</div>
        <div class="hint" v-else>点击敌人选择目标</div>
        <div class="error" v-if="store.state.error">{{ store.state.error }}</div>
      </div>
    </footer>

    <div class="banner" v-if="store.state.banner">{{ store.state.banner }}</div>

    <div class="showcase" v-if="store.state.showcase" aria-hidden="true">
      <img :src="store.assetUrl(store.state.showcase.art)" alt=""
           :style="{ animationDuration: store.state.showcaseMs + 'ms' }">
    </div>
  </div>
  `,
};
