// View: declarative combat screen. Reads the ViewModel, emits commands, owns no rules.
import { store as storeRef } from "../app.js";

export const CombatView = {
  props: ["store"],
  computed: {
    s() { return this.store.state; },
    session() { return this.store.session.value; },
    combat() { return this.store.combat.value; },
    enemies() { return this.store.enemies.value; },
    hand() { return this.store.hand.value; },
  },
  methods: {
    body(card) { return this.store.cardBody(card.type); },
    frame(card) { return this.store.cardFrame(card.rarity); },
    glyph(card) { return `/assets/generated/icon_${this.store.kindIcon[card.type] || "star"}.png`; },
    gem() { return "/assets/generated/icon_cost_gem.png"; },
    portrait(enemy) { return `/assets/generated/enemy_${enemy.def_id}.png`; },
    intent(enemy) { return this.store.intentIcon(enemy.intent); },
    hostile(enemy) { return this.store.isHostile(enemy.intent); },
    hpRatio(enemy) { return Math.max(0, Math.min(1, enemy.hp / Math.max(1, enemy.max_hp))); },
    selected(enemy) { return this.s.target === enemy.id; },
    play(card) { this.store.playCard(card); },
    pick(enemy) { this.store.selectTarget(enemy); },
    potion(item) { this.store.usePotion(item); },
    emptySlots() {
      const used = (this.session.potions || []).length;
      return Math.max(0, 3 - used);
    },
  },
  template: `
  <div class="stage">
    <header class="hud">
      <div>
        <div class="title">战斗</div>
        <div class="subtitle">{{ session.mode }} · 第 {{ session.floor }}/{{ session.floors_total }} 层 · 第 {{ combat.turn }} 回合</div>
      </div>
      <div class="spacer"></div>
      <div class="hp-block">
        <div class="hp-label"><span>生命</span><span>{{ session.hp }}/{{ session.max_hp }}</span></div>
        <div class="bar"><i :style="{ "--fill": (session.hp / Math.max(1, session.max_hp) * 100) + "%" }"></i></div>
      </div>
      <div class="gold-chip">
        <img src="/assets/generated/icon_coin.png" alt="">
        <span>{{ session.gold }}</span>
      </div>
      <div class="relic-row">
        <span class="relic" v-for="relic in session.relics" :key="relic.id">{{ relic.name }}</span>
      </div>
    </header>

    <main class="field">
      <section class="energy">
        <div class="orb">{{ combat.energy }}/{{ combat.max_energy }}</div>
        <div class="orb-label">能量</div>
        <div class="piles">
          <div>抽牌堆 <b>{{ combat.piles.draw }}</b></div>
          <div>弃牌堆 <b>{{ combat.piles.discard }}</b></div>
          <div>消耗堆 <b>{{ combat.piles.exhaust }}</b></div>
        </div>
      </section>

      <section class="enemies">
        <article
          v-for="enemy in enemies"
          :key="enemy.id"
          class="enemy"
          :class="{ targeted: selected(enemy), dead: !enemy.alive }"
          @click="pick(enemy)"
        >
          <div class="enemy-head">
            <span class="enemy-name">{{ enemy.name }}</span>
          </div>
          <div class="enemy-hpbar">
            <div class="bar"><i :style="{ "--fill": (hpRatio(enemy) * 100) + '%' }"></i><span>{{ enemy.hp }}/{{ enemy.max_hp }}</span></div>
          </div>
          <div class="intent" :class="{ hostile: hostile(enemy) }" v-if="enemy.alive && enemy.intent && enemy.intent.label">
            <img :src="intent(enemy)" alt="">
            <span>{{ enemy.intent.label }}</span>
          </div>
          <img class="portrait" :src="portrait(enemy)" :alt="enemy.name">
          <div class="chips">
            <span class="chip" v-if="enemy.block">格挡 {{ enemy.block }}</span>
            <span class="chip" v-for="status in enemy.statuses" :key="status.key">{{ status.label }} {{ status.amount }}</span>
          </div>
        </article>
      </section>

      <aside class="log">
        <h4>战斗记录</h4>
        <div class="row" :class="line.tone" v-for="(line, index) in s.log.slice(-40)" :key="index">{{ line.text }}</div>
      </aside>
    </main>

    <footer class="hand-area">
      <div class="potions">
        <div class="potion" v-for="item in session.potions" :key="item.index" @click="potion(item)">
          <img src="/assets/generated/icon_potion.png" alt="">
          <span>p{{ item.index + 1 }} {{ item.name }}</span>
        </div>
        <div class="potion empty" v-for="slot in emptySlots()" :key="'empty' + slot">
          <img src="/assets/generated/icon_potion.png" alt="">
          <span>空药水槽</span>
        </div>
      </div>

      <div class="hand">
        <div
          v-for="card in hand"
          :key="card.uid"
          class="card"
          :class="[card.type === '攻击' ? 'attack' : card.type === '技能' ? 'skill' : 'power', { unplayable: !card.playable }]"
          :style="{ backgroundImage: 'url(' + body(card) + ')' }"
          @click="play(card)"
        >
          <div class="frame" :style="{ backgroundImage: 'url(' + frame(card) + ')' }"></div>
          <div class="gem" :style="{ backgroundImage: 'url(' + gem() + ')' }">{{ card.cost }}</div>
          <div class="kind" :style="{ backgroundImage: 'url(' + glyph(card) + ')' }"></div>
          <div class="name-text">{{ card.name }}</div>
          <div class="desc">{{ card.desc }}</div>
          <div class="blocked" v-if="!card.playable">能量不足</div>
          <div class="foot"><span>{{ card.type }}</span><span>[{{ card.uid.slice(-1) }}]</span></div>
        </div>
      </div>

      <div class="actions">
        <button class="btn" @click="store.endTurn()">结束回合 [E]</button>
        <div class="hint" v-if="s.target">目标：{{ (enemies.find(e => e.id === s.target) || {}).name }}</div>
        <div class="hint" v-else>点击敌人选择目标</div>
        <div class="error" v-if="s.error">{{ s.error }}</div>
      </div>
    </footer>

    <div class="banner" v-if="s.banner">{{ s.banner }}</div>
  </div>
  `,
};
