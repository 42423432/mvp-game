// Glossary for the statuses and mechanics the backend can put on a card, an enemy or the player.
// Labels mirror backend/domain/entities.py STATUS_LABELS, so a chip and its tooltip always agree.

export const KEYWORDS = [
  { key: "strength", name: "力量", text: "每层让攻击伤害 +1，回合结束不消失。" },
  { key: "vulnerable", name: "易伤", text: "受到的伤害 +50%，回合结束减少 1 层。" },
  { key: "weak", name: "虚弱", text: "造成的伤害 -25%，回合结束减少 1 层。" },
  { key: "poison", name: "中毒", text: "回合结束失去等同层数的生命，然后层数 -1。" },
  { key: "thorns", name: "荆棘", text: "被攻击时对攻击者反弹等同层数的伤害（受其易伤加成）。" },
  { key: "stun", name: "眩晕", text: "跳过该敌人的下一次行动。" },
];

export const MECHANICS = [
  { name: "格挡", text: "先抵伤害再扣生命，你的格挡在你的回合开始时清零。" },
  { name: "引爆", text: "把目标身上的中毒层数一次性换成伤害，然后清空中毒。" },
  { name: "跨回合能量", text: "有些牌会把能量存到下回合（蓄能），下回合开始时额外获得；回合结束时没花完的能量不会保留。" },
  { name: "消耗", text: "打出后移出本场战斗，不会回到抽牌堆。" },
  { name: "废牌堆", text: "打出的牌与回合结束的手牌进入废牌堆；抽牌堆空时，废牌堆洗回抽牌堆。" },
];

const BY_KEY = Object.fromEntries(KEYWORDS.map((item) => [item.key, item]));

export function keywordFor(key) {
  return BY_KEY[key] || { key, name: key, text: "" };
}
