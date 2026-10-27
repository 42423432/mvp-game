// 结算 screen for victory / defeat.
export const GameoverView = {
  props: ["store"],
  computed: {
    session() {
      return this.store.session.value;
    },
    victory() {
      return (this.store.state.view || {}).screen === "victory";
    },
    stats() {
      const session = this.session;
      return [
        { label: "层数", value: `${session.floor ?? "?"} / ${session.floors_total ?? "?"}` },
        { label: "回合", value: String(this.store.state.turn || 0) },
        { label: "金币", value: String(session.gold ?? 0) },
        { label: "牌组", value: String(session.deck_size ?? (session.deck || []).length) },
      ];
    },
  },
  methods: {
    again() {
      this.store.start(this.store.state.mode);
    },
    menu() {
      this.store.toMenu();
    },
  },
  template: `
  <div class="stage gameover-stage" :class="victory ? 'win' : 'lose'">
    <div class="bg-vignette" aria-hidden="true"></div>
    <div class="bg-dust" aria-hidden="true"></div>

    <div class="result">
      <div class="stamp">{{ victory ? "通关" : "倒下" }}</div>
      <p class="result-sub">{{ victory ? "你走到了深渊的尽头" : "深渊吞下了又一个挑战者" }}</p>

      <div class="stat-grid">
        <div class="stat" v-for="item in stats" :key="item.label">
          <span class="stat-label">{{ item.label }}</span>
          <span class="stat-value">{{ item.value }}</span>
        </div>
      </div>

      <div class="result-actions">
        <button class="btn primary" type="button" @click="again">再来一局</button>
        <button class="btn" type="button" @click="menu">回菜单</button>
      </div>
    </div>
  </div>
  `,
};
