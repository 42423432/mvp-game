// 牌组与牌堆：册页 + 书签。
//
// The list is grouped by card type (攻击 / 技能 / 能力) instead of showing one row per copy:
// identical cards merge into a single row with ×N, and each group header carries its count.
// Every field comes from the DTO: session.deck[] carries cost/type/desc/flavor, and
// combat.pile_cards carries the pile contents sorted so the draw order cannot leak.
const TYPE_ORDER = ["attack", "skill", "power"];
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
        list.push({ id: "discard", label: `废牌堆 ${this.piles.discard.length}` });
        list.push({ id: "exhaust", label: `消耗堆 ${this.piles.exhaust.length}` });
      }
      return list;
    },
    cards() {
      if (this.tab === "deck" || !this.combat) return this.deck;
      return this.piles[this.tab] || [];
    },
    groups() {
      const buckets = { attack: [], skill: [], power: [] };
      for (const card of this.cards) (buckets[card.kind] || buckets.attack).push(card);
      return TYPE_ORDER.map((kind) => {
        const rows = new Map();
        for (const card of buckets[kind]) {
          const key = `${card.card_id}|${card.upgraded}`;
          const existing = rows.get(key);
          if (existing) existing.count += 1;
          else rows.set(key, { ...card, count: 1 });
        }
        const cards = Array.from(rows.values()).sort(
          (left, right) =>
            left.cost - right.cost || String(left.name).localeCompare(String(right.name), "zh")
        );
        return { kind, label: TYPE_LABELS[kind], total: buckets[kind].length, cards };
      }).filter((group) => group.total > 0);
    },
    note() {
      return this.tab === "deck"
        ? "牌组里的每一张牌都会进入抽牌堆；同名同升级合并显示数量。"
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
  },
  template: `
  <div class="deck-panel">
    <button class="ghost-btn" type="button" @click="toggle" :aria-expanded="open">
      牌组 {{ deck.length }}
    </button>

    <teleport to="body">
    <div class="deck-sheet" v-if="open" role="dialog" aria-modal="true" aria-label="牌组与牌堆">
      <div class="deck-head">
        <span>牌组 / 牌堆</span>
        <button class="ghost-btn" type="button" data-scroll-direction="up" aria-label="牌组向上翻页">↑</button>
        <button class="ghost-btn" type="button" data-scroll-direction="down" aria-label="牌组向下翻页">↓</button>
        <button class="ghost-btn" type="button" @click="toggle">关闭</button>
      </div>

      <div class="deck-tabs">
        <button class="ghost-btn" type="button" v-for="item in tabs" :key="item.id"
                :class="{ active: tab === item.id }" @click="pick(item.id)">
          {{ item.label }}
        </button>
      </div>

      <div class="deck-groups">
        <section class="deck-group" v-for="group in groups" :key="group.kind">
          <h4 class="deck-group-head">
            <span>{{ group.label }}</span>
            <span class="deck-count num">{{ group.total }}</span>
          </h4>
          <ul class="pile-list">
            <li v-for="card in group.cards" :key="card.card_id + '|' + card.upgraded" :class="card.kind">
              <span class="pile-cost num">{{ card.cost }}</span>
              <span class="pile-body">
                <span class="pile-name">
                  {{ card.name }}
                  <span class="deck-tag" v-if="card.upgraded">已升级</span>
                  <span class="deck-mult num" v-if="card.count > 1">×{{ card.count }}</span>
                </span>
                <span class="pile-desc">{{ card.desc }}</span>
                <span class="pile-flavor" v-if="card.flavor">{{ card.flavor }}</span>
              </span>
            </li>
          </ul>
        </section>
      </div>

      <p class="deck-note">{{ note }}</p>
    </div>
    </teleport>
  </div>
  `,
};
