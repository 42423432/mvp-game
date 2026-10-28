// Backend event -> battle-log copy.
//
// Browser-side twin of render_event() in frontend/presenter/base.py, which is the authority:
// tests/architecture/test_web_event_text.py fails if the two sets of handled kinds drift apart,
// or if this table names a kind the backend cannot emit.

const STATUS_TEXT = { strength: "力量", vulnerable: "易伤", weak: "虚弱", poison: "中毒" };

const num = (value) => (value === undefined || value === null ? "?" : String(value));
const signed = (value) => (Number(value) >= 0 ? `+${num(value)}` : num(value));
const nameOf = (event, key = "name") => event[key] || event.target || "目标";
const whose = (event) => (event.target === "player" ? "你" : event.target === "all" ? "全体敌人" : nameOf(event));

const RULES = {
  card_played: (e) => [line(`打出 ${e.name ?? e.card}`, "good")],
  damage: (e) => {
    const blocked = e.blocked || 0;
    const loss = num(e.hp_loss);
    const suffix = blocked ? `（格挡 ${blocked}）` : "";
    return e.target === "player"
      ? [line(`你受到 ${loss} 点伤害${suffix}`, "bad")]
      : [line(`${nameOf(e)} 受到 ${loss} 点伤害${suffix}`, "good")];
  },
  block_gain: (e) =>
    e.target === "player"
      ? [line(`获得 ${num(e.amount)} 点格挡`, "info")]
      : [line(`${nameOf(e)} 获得 ${num(e.amount)} 点格挡`, "info")],
  status: (e) => [line(`${whose(e)} 获得 ${num(e.amount)} 层${STATUS_TEXT[e.status] ?? e.status}`, "info")],
  poison: (e) => [line(`${e.target === "player" ? "你" : nameOf(e)} 中毒失去 ${num(e.amount)} 点生命`, "bad")],
  heal: (e) => (e.name ? [line(`${e.name} 回复 ${num(e.amount)} 点生命`, "enemy")] : [line(`回复 ${num(e.amount)} 点生命`, "good")]),
  draw: (e) => [line(`抽 ${num(e.amount)} 张牌`, "info")],
  reshuffle: (e) => [line(`废牌堆重新洗牌，抽牌堆 +${num(e.amount)} 张`, "info")],
  energy: (e) => [line(`获得 ${num(e.amount)} 点能量`, "good")],
  exhaust: (e) => [line(`${e.name} 被消耗`, "info")],
  enemy_died: (e) => [line(`${nameOf(e)} 被击败！`, "good")],
  turn_start: (e) => [line(`—— 第 ${num(e.turn)} 回合 ——`, "info")],
  enemy_turn: () => [line("敌人行动…", "enemy")],
  combat_start: (e) => [line(`战斗开始：${(e.enemies || []).join("、")}`, "enemy")],
  combat_won: () => [line("战斗胜利", "good")],
  defeat: () => [line("你倒下了…", "bad")],
  gold: (e) => {
    const amount = Number(e.amount) || 0;
    return amount < 0 ? [line(`花费 ${-amount} 金币`, "info")] : [line(`获得 ${amount} 金币`, "good")];
  },
  relic: (e) => [line(`获得遗物 ${e.name}：${e.desc}`, "good")],
  reward: () => [line("选择一张牌加入牌组", "info")],
  card_added: (e) => [line(`${e.name} 加入牌组`, "good")],
  skip_reward: () => [line("跳过奖励", "info")],
  upgrade: (e) => [line(`${e.name} 升级成功`, "good")],
  potion_used: (e) => [line(`使用 ${e.name}`, "good")],
  potion_gained: (e) => [line(`获得药水：${e.name}`, "good")],
  max_hp: (e) => [line(`最大生命 ${signed(e.amount)}`, "bad")],
  node_chosen: (e) => [line(`进入节点：${e.node_kind}`, "info")],
  floor_advance: (e) => [line(`进入第 ${e.floor} 层`, "info")],
  invalid: (e) => [line(`无效操作：${e.reason}`, "bad")],
};

function line(text, tone) {
  return { text, tone };
}

export const HANDLED_EVENT_KINDS = Object.keys(RULES);

export function formatEvent(event) {
  const rule = event && RULES[event.kind];
  return rule ? rule(event) : [];
}
