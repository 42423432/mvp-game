// Backend event -> fx requests. Pure and DOM-free on purpose: this is the only place that knows
// which event deserves which effect, so it is the only place the mapping tests have to cover.
import { PAL } from "./color.js";

export const CRIT_DAMAGE = 15;

const KIND_PALETTE = { attack: PAL.attack, skill: PAL.skill, power: PAL.power };

const asTarget = (target) => (target === "player" ? "player" : target);

export function effectsFor(event, kindOf = () => "attack", reduceMotion = false) {
  if (!event || reduceMotion) return [];
  switch (event.kind) {
    case "damage": {
      if (event.target === "player") return [];
      const hit = event.hp_loss ?? event.amount ?? 0;
      return hit >= CRIT_DAMAGE
        ? [{ effect: "hit-spark", target: event.target, palette: PAL.fire }]
        : [{ effect: "hit-spark", target: event.target }];
    }
    case "enemy_died":
      return [{ effect: "death-burst", target: event.target }];
    case "card_played": {
      const kind = kindOf(event.card) || "attack";
      return [{ effect: "card-burst", target: "player", palette: KIND_PALETTE[kind] || PAL.attack }];
    }
    case "block_gain":
      return event.target === "player" ? [{ effect: "block-shield", target: "player" }] : [];
    case "heal":
      return [{ effect: "heal-aura", target: asTarget(event.target) }];
    case "poison":
      return [{ effect: "poison-bubble", target: asTarget(event.target) }];
    case "status":
      return event.status === "poison"
        ? [{ effect: "poison-bubble", target: asTarget(event.target) }]
        : [];
    default:
      return [];
  }
}
