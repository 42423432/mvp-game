// 通用选项屏：地图节点、奖励、遗物、商店、篝火、宝藏、事件与结算的「再来一局」
// 在后端都是同一个 choices 数组；这里只按 kind 换外观，不解释任何规则。
import { input } from "../input.js";
import { LogRibbon } from "./log.js";
import { DeckPanel } from "./deck.js";
import { RunHud, StageBackdrop } from "./chrome.js";

const HEADINGS = {
  map: "路线选择",
  reward: "选择一张牌",
  relic_reward: "选择一件遗物",
  shop: "商店",
  campfire: "篝火",
  treasure: "宝藏",
  outcome: "结算",
  event: "遭遇",
};

// 小标题只做气质，不承载信息（信息在 HUD 与选项里）。
const KICKERS = {
  map: "向下",
  reward: "拾取",
  relic_reward: "遗物",
  shop: "商市",
  campfire: "休整",
  treasure: "宝藏",
  outcome: "落定",
  event: "遭遇",
};

const CARD_SCREENS = new Set(["reward"]);
const ROUTE_SCREENS = new Set(["map"]);

export const ChoicesView = {
  props: ["store"],
  components: { LogRibbon, DeckPanel, RunHud, StageBackdrop },
  computed: {
    session() {
      return this.store.session.value;
    },
    view() {
      return this.store.state.view || {};
    },
    screen() {
      return this.view.screen || "";
    },
    story() {
      return this.store.story.value;
    },
    choices() {
      return this.store.choices.value;
    },
    heading() {
      // HUD 上只写界面类别；事件名由挂轴自己写，避免同一个名字出现三次。
      return HEADINGS[this.screen] || this.screen || "";
    },
    storyTitle() {
      return this.story ? this.story.name : "";
    },
    kicker() {
      if (this.story) return KICKERS.event;
      return KICKERS[this.screen] || "";
    },
    isMap() {
      return ROUTE_SCREENS.has(this.screen);
    },
    isShop() {
      return this.screen === "shop";
    },
    cardLayout() {
      return CARD_SCREENS.has(this.screen) || this.choices.some((choice) => choice.kind === "upgrade_card");
    },
    floors() {
      const total = Number(this.session.floors_total) || 0;
      return Array.from({ length: total }, (_, index) => index + 1);
    },
  },
  methods: {
    pick(choice) {
      if (choice.enabled === false) return;
      this.store.handleIntent(input.chooseOption(choice.index));
    },
    cardArt(choice) {
      return this.store.assetUrl(choice.card.art || "card_art_" + choice.card.kind);
    },
    // 商店把价格写进 detail 的首段（"60 金币 · ..."）；只做显示，不改文案。
    price(choice) {
      const match = /^(\d+)\s*金币/.exec(String(choice.detail || ""));
      return match ? match[1] : "";
    },
    detailText(choice) {
      return String(choice.detail || "").replace(/^\d+\s*金币\s*·\s*/, "");
    },
    optionClass(choice) {
      return {
        disabled: choice.enabled === false,
        "input-selected": this.store.state.selection?.kind === "choice" && this.store.state.selection.index === choice.index,
        "card-option": Boolean(choice.card) && this.screen !== "shop",
        "relic-option": choice.kind === "relic",
      };
    },
  },
  template: `
  <div class="stage choice-stage">
    <stage-backdrop />
    <run-hud :store="store" :title="heading" />

    <main class="field choice-field">
      <div class="choice-body" :class="{ 'has-route': isMap }">
        <div class="route" v-if="isMap" aria-hidden="true">
          <span
            class="route-node"
            v-for="n in floors"
            :key="n"
            :class="{ done: n < session.floor, current: n === session.floor, boss: n === session.floors_total }"
          >{{ n }}</span>
        </div>

        <div class="choice-main">
          <div class="choice-head" v-if="!story">
            <span class="choice-kicker" v-if="kicker">{{ kicker }}</span>
            <h2 class="choice-title">{{ heading }}</h2>
          </div>

          <div class="story-scroll" v-if="story">
            <div class="story-title">{{ storyTitle }}</div>
            <p class="story-text">{{ story.text }}</p>
          </div>

          <div class="options" data-input-group="choices" :class="{ cards: cardLayout, grid: !cardLayout && !isShop }">
            <button
              class="option"
              type="button"
              v-for="choice in choices"
              :key="choice.index"
              :data-choice-index="choice.index"
              :disabled="choice.enabled === false"
              :class="optionClass(choice)"
              :data-kind="choice.kind"
              @click="pick(choice)"
            >
              <span class="price num" v-if="price(choice)">{{ price(choice) }}</span>
              <span class="option-cost num" v-if="choice.card">{{ choice.card.cost }}</span>
              <span
                class="option-card"
                v-if="choice.card"
                :style="{ backgroundImage: 'url(' + cardArt(choice) + ')' }"
                aria-hidden="true"
              ></span>
              <span class="option-body">
                <span class="option-label">{{ choice.label }}</span>
                <span class="option-detail" v-if="choice.detail">{{ detailText(choice) }}</span>
                <span class="option-flavor" v-if="choice.card && choice.card.flavor">{{ choice.card.flavor }}</span>
              </span>
              <span class="option-index num" v-if="choice.index < 9">{{ choice.index + 1 }}</span>
            </button>
          </div>

          <div class="error" v-if="store.state.error">{{ store.state.error }}</div>
          <log-ribbon :store="store" :limit="3" v-if="!isMap" />
        </div>
      </div>
    </main>
  </div>
  `,
};
