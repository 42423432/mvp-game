// Damage numbers for one target ("player" or an enemy id). Absolutely positioned inside
// whatever element owns that target, so no coordinate math is needed.
export const FloatLayer = {
  props: ["store", "target"],
  computed: {
    items() {
      return (this.store.state.floats || []).filter((item) => item.target === this.target);
    },
  },
  template: `
  <div class="float-layer" aria-hidden="true">
    <span class="float" :class="item.tone" v-for="item in items" :key="item.id">{{ item.text }}</span>
  </div>
  `,
};
