"""Pure text rendering of a view model - no input, no state."""

WIDTH = 68


def wrap(value: str, limit: int) -> list:
    lines, current = [], ""
    for char in str(value):
        if len(current) >= limit:
            lines.append(current)
            current = ""
        current += char
    if current:
        lines.append(current)
    return lines


def _bar(current: int, total: int, width: int = 12) -> str:
    if total <= 0:
        return "-" * width
    filled = int(round(width * max(0, min(current, total)) / total))
    return "#" * filled + "." * (width - filled)


def _header(vm) -> list:
    left = f"{vm.title}  {vm.subtitle}"
    right = f"生命 {vm.hp}/{vm.max_hp} 金币 {vm.gold}"
    return ["=" * WIDTH, left, f"{right}  {_bar(vm.hp, vm.max_hp)}"]


def _combat(vm) -> list:
    lines = []
    if vm.energy_label or vm.block:
        extra = f"能量 {vm.energy_label}" if vm.energy_label else ""
        if vm.block:
            extra += f"  格挡 {vm.block}"
        if vm.statuses:
            extra += f"  {vm.statuses}"
        lines.append(extra.strip())
    if vm.enemies:
        lines.append("-" * WIDTH)
        lines.append("敌人")
        for enemy in vm.enemies:
            block = f" 格挡 {enemy.block}" if enemy.block else ""
            statuses = f" [{enemy.statuses}]" if enemy.statuses else ""
            lines.append(
                f"  [{enemy.index}] {enemy.name}  {enemy.hp}/{enemy.max_hp}{block}"
                f"  意图 {enemy.intent}{statuses}"
            )
    if vm.hand:
        lines.append("-" * WIDTH)
        piles = vm.piles or {}
        lines.append(f"手牌（抽 {piles.get('draw', 0)} / 弃 {piles.get('discard', 0)} / 耗 {piles.get('exhaust', 0)}）")
        for card in vm.hand:
            mark = "+" if card.playable else "-"
            lines.append(f"  [{card.index}] {card.name:<8s} {card.cost}费 {card.kind}  {card.desc}  {mark}")
    if vm.target_prompt:
        lines.append(vm.target_prompt)
    if getattr(vm, "potions", None):
        lines.append("药水：" + "、".join(f"p{item['index'] + 1} {item['name']}" for item in vm.potions))
    lines.append("  [1-9] 出牌   p1-p3 用药水   t 换目标   e 结束回合   q 退出")
    return lines


def _choices(vm) -> list:
    lines = ["-" * WIDTH]
    story = getattr(vm, "story", None)
    if story:
        lines.append(f"【{story.get('name', '')}】")
        for line in wrap(str(story.get("text", "")), WIDTH - 4):
            lines.append("  " + line)
        lines.append("-" * WIDTH)
    for choice in vm.choices:
        disabled = "" if choice.enabled else "（不可选）"
        lines.append(f"  [{choice.index}] {choice.label}{disabled}")
        if choice.detail:
            lines.append(f"        {choice.detail}")
    lines.append("  [序号] 选择   q 退出")
    return lines


def _footer(vm) -> list:
    lines = []
    if vm.relics:
        lines.append("遗物：" + "、".join(name for name, _ in vm.relics))
    if vm.log:
        lines.append("-" * WIDTH)
        for line in vm.log[-6:]:
            lines.append("  " + line.text)
    hud = vm.hud or {}
    hud_bits = [f"输入 {hud.get('input_mode', '?')}"]
    if hud.get("last_intent"):
        hud_bits.append(f"意图 {hud['last_intent']}")
    if hud.get("message"):
        hud_bits.append(str(hud["message"]))
    lines.append("-" * WIDTH)
    lines.append("  " + " | ".join(hud_bits))
    lines.append("=" * WIDTH)
    return lines


def render(vm) -> str:
    lines = _header(vm)
    if vm.screen == "combat":
        lines.extend(_combat(vm))
    else:
        lines.extend(_choices(vm))
    lines.extend(_footer(vm))
    return "\n".join(lines)
