// Deck viewer and pile browser.
//
// Every field shown here comes from the DTO: session.deck[] carries cost/type/desc, and
// combat.pile_cards carries the pile contents sorted by (cost, name) so the draw order cannot leak.
const TYPE_LABELS = { attack: "攻击", skill: "技能", power: "能力" };

export const DeckPanel = {
  props: ["store"],
  computed: {
    deck() {
      return this.store.deck.value;
    },
    combat() {
      return this.store.combat.value;
    },
    open() {
      return this.store.state.deckOpen;
    },
    tab() {
      // Outside combat there are no piles: fall back to the deck rather than a stale tab.
      return this.combat ? this.store.state.deckTab : "deck";
    },
    piles() {
      return this.store.pileCards.value;
    },
    tabs() {
      const list = [{ id: "deck", label: `牌组 ${this.deck.length}` }];
      if (this.combat) {
        list.push({ id: "draw", label: `抽牌堆 ${this.piles.draw.length}` });
        list.push({ id: "discard", label: `弃牌堆 ${this.piles.discard.length}` });
        list.push({ id: "exhaust", label: `消耗堆 ${this.piles.exhaust.length}` });
      }
      return list;
    },
    cards() {
      if (this.tab === "deck" || !this.combat) return this.deck;
      return this.piles[this.tab] || [];
    },
    note() {
      return this.tab === "deck"
        ? "牌组里的每一张牌都会进入抽牌堆。"
        : "牌堆只显示内容，不显示顺序。";
    },
  },
  methods: {
    toggle() {
      if (this.open) this.store.closeDeck();
      else this.store.openDeck("deck");
    },
    pick(id) {
      this.store.openDeck(id);
    },
    typeLabel(card) {
      return TYPE_LABELS[card.kind] || "";
    },
  },
  template: `
  <div class="deck-panel">
    <button class="ghost-btn" type="button" @click="toggle" :aria-expanded="open">
      牌组 {{ deck.length }}
    </button>

    <div class="deck-sheet" v-if="open" role="dialog" aria-label="牌组与牌堆">
      <div class="deck-head">
        <span>牌组 / 牌堆</span>
        <button class="ghost-btn" type="button" @click="toggle">关闭</button>
      </div>

      <div class="deck-tabs">
        <button class="ghost-btn" type="button" v-for="item in tabs" :key="item.id"
                :class="{ active: tab === item.id }" @click="pick(item.id)">
          {{ item.label }}
        </button>
      </div>

      <ul class="pile-list">
        <li v-for="card in cards" :key="card.uid" :class="card.kind">
          <span class="pile-cost num">{{ card.cost }}</span>
          <span class="pile-body">
            <span class="pile-name">
              {{ card.name }}
              <span class="deck-tag" v-if="card.upgraded">已升级</span>
            </span>
            <span class="pile-desc">{{ card.desc }}</span>
            <span class="pile-flavor" v-if="card.flavor">{{ card.flavor }}</span>
          </span>
          <span class="pile-type">{{ typeLabel(card) }}</span>
        </li>
      </ul>

      <p class="deck-note">{{ note }}</p>
    </div>
  </div>
  `,
};
