"""Art pipeline contract: every asset the view asks for must exist and be at raster scale."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, ".pylibs"))

try:
    from legacy.pygameview import assets  # noqa: E402
except ModuleNotFoundError:  # pygame-ce not installed: the art checks cannot run
    assets = None

CARD_KINDS = ("attack", "skill", "power")
CARD_RARITIES = ("common", "uncommon", "rare")
ICONS = (
    "sword", "shield", "star", "attack", "attack_multi", "block", "debuff", "buff",
    "coin", "heart", "potion", "draw", "cost_gem",
)
ENEMIES = (
    "slime", "toad", "spider", "thug", "golem", "warden",
    "shaman", "archer", "hound", "depth_lord", "corrupted_bishop",
)
OTHER = ("panel_frame", "btn_normal", "btn_hover", "btn_disabled", "panel_log")
# Stage dressing for the web view: full-bleed layers plus the menu frame.
STAGE = ("vignette", "dust", "rune_ring", "energy_orb", "title_lockup", "player_hero", "arena_floor")
# Web-only card illustrations (the desktop views never load these).
CARD_ART = ("card_art_attack", "card_art_skill", "card_art_power")
GLOWS = ("card_glow_rare", "card_glow_uncommon", "card_glow_power")

MIN_SIZE = {
    "card_body": (320, 448),
    "card_frame": (320, 448),
    "card_glow": (320, 448),
    "icon": (48, 48),
    "enemy": (224, 224),
    "panel_frame": (128, 128),
    "btn": (128, 128),
    "vignette": (1280, 760),
    "dust": (512, 512),
    "rune_ring": (900, 900),
    "energy_orb": (256, 256),
    "title_lockup": (1000, 200),
    "player_hero": (160, 200),
    "arena_floor": (900, 260),
    "card_art": (320, 160),
}


def png_size(path):
    """Read width/height straight from the PNG header (no pygame needed)."""
    with open(path, "rb") as handle:
        head = handle.read(24)
    width = int.from_bytes(head[16:20], "big")
    height = int.from_bytes(head[20:24], "big")
    return width, height


@unittest.skipUnless(assets is not None, 'pygame-ce not installed in .pylibs')
class AssetPresenceTest(unittest.TestCase):
    def test_asset_dir_exists(self):
        self.assertTrue(os.path.isdir(assets.ASSET_DIR), f"missing art dir: {assets.ASSET_DIR}")

    def _assert_present(self, name):
        path = os.path.join(assets.ASSET_DIR, f"{name}.png")
        self.assertTrue(os.path.exists(path), f"missing art: {name}.png (run tools/build_svg_assets.py + assets/render.mjs)")

    def test_card_bodies(self):
        for kind in CARD_KINDS:
            self._assert_present(f"card_body_{kind}")

    def test_card_frames(self):
        for rarity in CARD_RARITIES:
            self._assert_present(f"card_frame_{rarity}")

    def test_icons(self):
        for name in ICONS:
            self._assert_present(f"icon_{name}")

    def test_enemies(self):
        for def_id in ENEMIES:
            self._assert_present(f"enemy_{def_id}")

    def test_other_ui_and_glows(self):
        for name in OTHER + GLOWS:
            self._assert_present(name)

    def test_stage_dressing(self):
        for name in STAGE:
            self._assert_present(name)


@unittest.skipUnless(assets is not None, 'pygame-ce not installed in .pylibs')
class AssetScaleTest(unittest.TestCase):
    def test_assets_are_rasterised_at_2x(self):
        checks = []
        for kind in CARD_KINDS:
            checks.append(("card_body", f"card_body_{kind}"))
        for rarity in CARD_RARITIES:
            checks.append(("card_frame", f"card_frame_{rarity}"))
        for def_id in ENEMIES:
            checks.append(("enemy", f"enemy_{def_id}"))
        for name in ICONS:
            checks.append(("icon", f"icon_{name}"))
        for kind in ("panel_frame", "btn_normal"):
            checks.append(("panel_frame" if kind == "panel_frame" else "btn", kind))

        for group, name in checks:
            path = os.path.join(assets.ASSET_DIR, f"{name}.png")
            if not os.path.exists(path):
                continue
            width, height = png_size(path)
            min_w, min_h = MIN_SIZE[group]
            with self.subTest(asset=name):
                self.assertGreaterEqual(width, min_w, f"{name} too narrow ({width}px)")
                self.assertGreaterEqual(height, min_h, f"{name} too short ({height}px)")


@unittest.skipUnless(assets is not None, 'pygame-ce not installed in .pylibs')
class MissingAssetFallbackTest(unittest.TestCase):
    def test_missing_assets_degrade_to_none(self):
        original = assets.ASSET_DIR
        assets.ASSET_DIR = os.path.join(original, "__does_not_exist__")
        try:
            self.assertFalse(assets.available("card_body_attack"))
            self.assertIsNone(assets.load("card_body_attack"))
            self.assertIsNone(assets.enemy("slime", (64, 64)))
        finally:
            assets.ASSET_DIR = original


ASSET_DIR = os.path.join(PROJECT_ROOT, "assets", "generated")


class AssetContractTest(unittest.TestCase):
    """Art contract that runs without pygame, by reading PNG headers directly.

    The suites above are skipped whenever .pylibs holds a build for a different CPython
    than the one running the tests, which would otherwise leave the art unchecked.
    """

    def _size(self, name):
        path = os.path.join(ASSET_DIR, f"{name}.png")
        self.assertTrue(
            os.path.exists(path),
            f"missing art: {name}.png (run tools/build_svg_assets.py + assets/render.mjs)",
        )
        return png_size(path)

    def test_every_expected_asset_exists(self):
        expected = [f"card_body_{kind}" for kind in CARD_KINDS]
        expected += [f"card_frame_{rarity}" for rarity in CARD_RARITIES]
        expected += [f"icon_{name}" for name in ICONS]
        expected += [f"enemy_{def_id}" for def_id in ENEMIES]
        expected += list(OTHER) + list(GLOWS) + list(STAGE) + list(CARD_ART)
        for name in expected:
            with self.subTest(asset=name):
                self._size(name)

    def test_assets_meet_their_minimum_size(self):
        groups = {f"card_body_{kind}": "card_body" for kind in CARD_KINDS}
        groups.update({f"card_frame_{rarity}": "card_frame" for rarity in CARD_RARITIES})
        groups.update({f"enemy_{def_id}": "enemy" for def_id in ENEMIES})
        groups.update({f"icon_{name}": "icon" for name in ICONS})
        groups["panel_frame"] = "panel_frame"
        groups.update({f"btn_{state}": "btn" for state in ("normal", "hover", "disabled")})
        groups.update({name: name for name in STAGE})
        groups.update({name: "card_art" for name in CARD_ART})

        for name, group in groups.items():
            width, height = self._size(name)
            min_w, min_h = MIN_SIZE[group]
            with self.subTest(asset=name):
                self.assertGreaterEqual(width, min_w, f"{name} too narrow ({width}px)")
                self.assertGreaterEqual(height, min_h, f"{name} too short ({height}px)")


if __name__ == "__main__":
    unittest.main()
