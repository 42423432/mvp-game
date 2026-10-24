"""Shop node: the only place gold is spent.

One module owns the slot list so the projector and the command handler can never disagree
about what index N means.
"""

from . import cards as cardlib
from . import potions as potionlib
from . import relics as reliclib

CARD_PRICE = {cardlib.COMMON: 35, cardlib.UNCOMMON: 50, cardlib.RARE: 70}
RELIC_PRICE = 80
REMOVE_PRICE = 50
CARDS_ON_SALE = 3


def card_price(card_id: str) -> int:
    return CARD_PRICE.get(cardlib.card_def(card_id)["rarity"], 40)


def build(run) -> dict:
    """Roll the stock for this shop visit (deterministic through run.rng)."""
    pool = cardlib.reward_pool(run.floor, lambda: run.rng.randint(1, 100, "shop_rarity") / 100.0)
    cards = []
    for _ in range(CARDS_ON_SALE):
        candidates = [card_id for card_id in pool if card_id not in cards]
        if not candidates:
            break
        cards.append(run.rng.choice(candidates, "shop_card"))
    relics = [relic for relic in reliclib.RELIC_POOL if relic not in run.relics]
    relic = run.rng.choice(relics, "shop_relic") if relics else None
    potion = potionlib.random_id(run.rng, "shop_potion")
    return {"cards": cards, "relic": relic, "potion": potion, "removed": False, "stage": "menu"}


def _removal_offers(deck) -> list:
    offers = [
        {
            "slot": "remove_card",
            "uid": card.uid,
            "price": 0,
            "label": cardlib.card_label(card),
            "detail": cardlib.describe(card.card_id, card.upgraded),
            "enabled": True,
        }
        for card in deck
    ]
    offers.append({"slot": "cancel", "price": 0, "label": "放弃删牌", "detail": "返回商店", "enabled": True})
    return offers


def offers(shop: dict, gold: int, deck, potions=()) -> list:
    """Ordered shop slots; the list index is the ChooseOption index."""
    shop = shop or {}
    if shop.get("stage") == "remove":
        return _removal_offers(deck)

    items = []
    for card_id in shop.get("cards") or []:
        price = card_price(card_id)
        items.append(
            {
                "slot": "card",
                "card": card_id,
                "price": price,
                "label": cardlib.card_name(card_id),
                "detail": f"{price} 金币 · 费用 {cardlib.cost_of(card_id, False)} · "
                + cardlib.describe(card_id, False),
                "enabled": gold >= price,
            }
        )
    relic = shop.get("relic")
    if relic:
        items.append(
            {
                "slot": "relic",
                "relic": relic,
                "price": RELIC_PRICE,
                "label": f"遗物 {reliclib.relic_name(relic)}",
                "detail": f"{RELIC_PRICE} 金币 · " + reliclib.relic_desc(relic),
                "enabled": gold >= RELIC_PRICE,
            }
        )
    potion = shop.get("potion")
    if potion:
        price = potionlib.SHOP_PRICE
        full = len(list(potions or [])) >= potionlib.MAX_SLOTS
        items.append(
            {
                "slot": "potion",
                "potion": potion,
                "price": price,
                "label": f"药水 {potionlib.name_of(potion)}",
                "detail": f"{price} 金币 · " + potionlib.desc_of(potion) + ("（药水槽已满）" if full else ""),
                "enabled": gold >= price and not full,
            }
        )
    if not shop.get("removed"):
        items.append(
            {
                "slot": "remove",
                "price": REMOVE_PRICE,
                "label": "删牌服务",
                "detail": f"{REMOVE_PRICE} 金币 · 从牌组中移除一张牌",
                "enabled": gold >= REMOVE_PRICE,
            }
        )
    items.append({"slot": "leave", "price": 0, "label": "离开商店", "detail": "前往下一层", "enabled": True})
    return items
