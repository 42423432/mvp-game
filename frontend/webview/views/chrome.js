// 共享舞台构件：氛围层、跑团 HUD、三种演出覆盖层。
// 它们只读 ViewModel，不产生任何命令，也不改变规则。
import { DeckPanel } from "./deck.js";

const CN = ["一", "二", "三", "四", "五", "六", "七", "八", "九"];
const MODE_LABELS = { classic: "经典", daily: "日挑战", endless: "无尽" };

export const StageBackdrop = {
  template: `
  <div class="ambience" aria-hidden="true">
    <div class="sky"></div>
    <div class="moon"></div>
    <div class="ridge far"></div>
    <div class="ridge near"></div>
    <div class="mist m1"></div>
    <div class="mist m2"></div>
    <div class="grain"></div>
  </div>
  `,
};

// 跑团 HUD：层号木牌 + 标题 / 下潜刻度 / 金币、遗物与牌组。
export const RunHud = {
  components: { DeckPanel },
  props: {
    store: { type: Object, required: true },
    title: { type: String, default: "" },
    detail: { type: String, default: "" },
  },
  computed: {
    session() {
      return this.store.session.value;
    },
    modeLabel() {
      return MODE_LABELS[this.session.mode] || this.session.mode || "";
    },
    nodes() {
      const total = Number(this.session.floors_total) || 0;
      if (total < 2 || total > 9) return [];
      return Array.from({ length: total }, (_, index) => ({
        n: index + 1,
        label: CN[index],
        boss: index + 1 === total,
      }));
    },
    line() {
      const base = [this.modeLabel, `第 ${this.session.floor ?? "?"}/${this.session.floors_total ?? "?"} 层`];
      if (this.detail) base.push(this.detail);
      if (this.session.seed != null) base.push(`种子 ${this.session.seed}`);
      return base.filter(Boolean).join(" · ");
    },
  },
  template: `
  <header class="hud">
    <div class="hud-left">
      <div class="plaque">
        <span class="k">第</span><span class="n">{{ session.floor }}</span><span class="k">层</span>
      </div>
      <div class="hud-meta">
        <div class="hud-title">{{ title }}</div>
        <div class="hud-line">{{ line }}</div>
      </div>
    </div>

    <div class="depth" v-if="nodes.length" aria-hidden="true">
      <template v-for="(node, index) in nodes" :key="node.n">
        <span class="depth-link" v-if="index" :class="{ done: node.n <= session.floor }"></span>
        <span
          class="depth-node"
          :class="{ done: node.n < session.floor, now: node.n === session.floor, boss: node.boss }"
        >{{ node.label }}</span>
      </template>
    </div>
    <div v-else></div>

    <div class="hud-right">
      <div class="gold"><span class="coin"></span><b class="num">{{ session.gold }}</b></div>
      <div class="relics">
        <span class="relic" v-for="relic in session.relics" :key="relic.id" :title="relic.desc">{{ relic.name }}</span>
      </div>
      <deck-panel :store="store" />
    </div>
  </header>
  `,
};

// 层数降临：墨从上方漫下，层号浮起，朱印落定。
export const FloorVeil = {
  props: ["store"],
  computed: {
    show() {
      return this.store.state.floorShow;
    },
    floor() {
      return this.store.state.floorNum;
    },
    seq() {
      return this.store.state.floorSeq;
    },
  },
  template: `
  <div class="floor-veil" v-if="show" :key="seq" aria-hidden="true">
    <div class="ink-wash"></div>
    <div class="floor-num"><span>第</span><b>{{ floor }}</b><span>层</span></div>
    <div class="floor-seal">潜入</div>
  </div>
  `,
};

// 首领登场：圆相张开，名号浮现，印落。
export const BossIntro = {
  props: ["store"],
  computed: {
    show() {
      return this.store.state.bossShow;
    },
    name() {
      return this.store.state.bossName;
    },
    seq() {
      return this.store.state.bossSeq;
    },
  },
  template: `
  <div class="boss-intro" v-if="show" :key="seq" aria-hidden="true">
    <div class="boss-ring"></div>
    <div class="boss-name">{{ name }}</div>
    <div class="boss-seal">首领</div>
  </div>
  `,
};

// 回合开始：一笔横扫 + 回合数。
export const TurnBanner = {
  props: ["store"],
  computed: {
    show() {
      return this.store.state.turnShow;
    },
    turn() {
      return this.store.state.turnNum;
    },
    seq() {
      return this.store.state.turnSeq;
    },
  },
  template: `
  <div class="turn-banner" v-if="show" :key="seq" aria-hidden="true">
    <span class="stroke"></span>
    <b>第 {{ turn }} 回合</b>
    <span class="turn-seal">自 己 的 回 合</span>
  </div>
  `,
};

// 洗牌：墨旋。
export const ReshuffleVeil = {
  props: ["store"],
  computed: {
    show() {
      return this.store.state.shuffling;
    },
  },
  template: `
  <div class="reshuffle-veil" v-if="show" aria-hidden="true"><div class="swirl"></div></div>
  `,
};
