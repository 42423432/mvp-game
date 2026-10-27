"""Small canvas drawing helpers shared by every panel."""

from . import theme


def round_rect(canvas, x1, y1, x2, y2, radius=10, **kwargs):
    radius = min(radius, abs(x2 - x1) // 2, abs(y2 - y1) // 2)
    points = [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def bar(canvas, x, y, width, height, ratio, color, background=theme.PANEL_ALT, outline=""):
    ratio = max(0.0, min(1.0, ratio))
    round_rect(canvas, x, y, x + width, y + height, radius=height // 2, fill=background, outline=outline or background)
    if ratio > 0:
        filled = max(height, int(width * ratio))
        round_rect(canvas, x, y, x + filled, y + height, radius=height // 2, fill=color, outline=color)
    return ratio


def label(canvas, x, y, text, font=theme.FONT_BODY, fill=theme.TEXT, anchor="w"):
    return canvas.create_text(x, y, text=text, font=font, fill=fill, anchor=anchor)


def panel(canvas, x1, y1, x2, y2, fill=theme.PANEL):
    return round_rect(canvas, x1, y1, x2, y2, radius=12, fill=fill, outline=theme.LINE)


def chip(canvas, x, y, text, color=theme.TEXT, fill=theme.PANEL_ALT, font=theme.FONT_SMALL):
    width = 12 + len(text) * 11
    round_rect(canvas, x, y, x + width, y + 20, radius=10, fill=fill, outline=fill)
    canvas.create_text(x + width / 2, y + 10, text=text, font=font, fill=color)
    return width
