// 结算屏：一张摊开的残卷账本，而不是四个数字。
import { DeckPanel } from "./deck.js";
import { StageBackdrop } from "./chrome.js";

const MODE_LABELS = { classic: "经典", daily: "日挑战", endless: "无尽" };

export const GameoverView = {
  props: ["store"],
  components: { DeckPanel, StageBackdrop },
  computed: {
    session() {
      return this.store.session.value;
    },
    victory() {
      return (this.store.state.view || {}).screen === "victory";
    },
    stats() {
      const session = this.session;
      const counters = session.stats || {};
      return [
        { label: "层数", value: `${session.floor ?? "?"} / ${session.floors_total ?? "?"}` },
        { label: "回合", value: String(counters.turns_played ?? this.store.state.turn ?? 0) },
        { label: "出牌", value: String(counters.cards_played ?? 0) },
        { label: "造成伤害", value: String(counters.damage_dealt ?? 0) },
        { label: "承受伤害", value: String(counters.damage_taken ?? 0) },
        { label: "精英击杀", value: String(counters.elites_killed ?? 0) },
        { label: "药水", value: String(counters.potions_used ?? 0) },
        { label: "获得金币", value: String(counters.gold_earned ?? 0) },
      ];
    },
    meta() {
      const session = this.session;
      const mode = MODE_LABELS[session.mode] || session.mode || "";
      return [
        mode,
        `种子 ${session.seed ?? "?"}`,
        `牌组 ${session.deck_size ?? (session.deck || []).length} 张`,
        `金币 ${session.gold ?? 0}`,
      ].join(" · ");
    },
    award() {
      return this.store.state.lastAward;
    },
  },
  methods: {
    again() {
      this.store.start(this.store.state.mode);
    },
    menu() {
      // The run is over: nothing left to continue, so the pointer is dropped.
      this.store.abandon();
    },
  },
  template: `
  <div class="stage result-stage" :class="victory ? 'win' : 'lose'">
    <stage-backdrop />

    <div class="result-scroll">
      <div class="result-head">
        <div class="result-stamp" :class="{ lose: !victory }">{{ victory ? "通关" : "倒下" }}</div>
        <div class="result-title">战绩</div>
        <p class="result-sub">{{ victory ? "你走到了深渊的尽头" : "深渊吞下了又一个挑战者" }}</p>
        <p class="result-meta">{{ meta }}</p>
        <p class="award" v-if="award && award.gained">
          +{{ award.gained }} XP<span v-if="award.leveled"> · 升到 Lv.{{ award.level }}</span>
        </p>
      </div>

      <div class="ledger">
        <div class="ledger-row" v-for="item in stats" :key="item.label">
          <span class="ledger-label">{{ item.label }}</span>
          <span class="ledger-value">{{ item.value }}</span>
        </div>
      </div>

      <div class="result-actions">
        <button class="seal-btn" type="button" @click="again">再来一局</button>
        <button class="ghost-btn" type="button" @click="menu">回菜单</button>
        <deck-panel :store="store" />
      </div>
    </div>
  </div>
  `,
};
