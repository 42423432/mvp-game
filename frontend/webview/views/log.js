// Shared battle-log ribbon: used by combat, choices and the结算 screens.
export const LogRibbon = {
  props: ["store", "limit"],
  computed: {
    rows() {
      const lines = this.store.state.log || [];
      return lines.slice(-(this.limit || 6));
    },
  },
  template: `
  <div class="log" role="log" aria-label="战斗记录">
    <div class="log-row" :class="'tone-' + line.tone" v-for="(line, index) in rows" :key="index">{{ line.text }}</div>
    <div class="log-empty" v-if="rows.length === 0">尚无记录</div>
  </div>
  `,
};
