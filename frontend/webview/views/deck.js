// Deck viewer. session.deck only carries {uid, card_id, name, upgraded}, so this panel
// shows exactly that and never invents a cost or description the backend did not send.
export const DeckPanel = {
  props: ["store"],
  data() {
    return { open: false };
  },
  computed: {
    deck() {
      return this.store.deck.value;
    },
  },
  methods: {
    toggle() {
      this.open = !this.open;
    },
  },
  template: `
  <div class="deck-panel">
    <button class="ghost-btn" type="button" @click="toggle" :aria-expanded="open">
      牌组 {{ deck.length }}
    </button>
    <div class="deck-sheet" v-if="open" role="dialog" aria-label="牌组">
      <div class="deck-head">
        <span>牌组 · {{ deck.length }} 张</span>
        <button class="ghost-btn" type="button" @click="toggle">关闭</button>
      </div>
      <ul class="deck-list">
        <li v-for="card in deck" :key="card.uid" :class="card.kind">
          <span class="deck-name">{{ card.name }}</span>
          <span class="deck-tag" v-if="card.upgraded">已升级</span>
        </li>
      </ul>
      <p class="deck-note">逐张查看抽牌堆/弃牌堆暂不支持：后端契约只提供计数。</p>
    </div>
  </div>
  `,
};
