"""Looks: optional, combinable, applied on top of a preset and a scroll feel."""

import json
import tempfile
import unittest
from pathlib import Path

from zentune import catalog as catalog_mod
from zentune import engine
from zentune.prefsfile import PrefsFile, same_value
from zentune.profiles import Profile

P1 = "dom.ipc.processPrelaunch.fission.number"
LEFT = "zen.view.experimental-force-window-controls-left"
NOBAR = "zen.view.experimental-no-window-controls"
GAP = "zen.theme.content-element-separation"

RAW = {
    "meta": {"verified_on": "test", "zen_version": "1.24.1b"},
    "prefs": {
        P1: {"type": "int", "area": "memory", "summary": "s", "default": 3, "why": "w"},
        LEFT: {"type": "bool", "area": "look", "status": "look", "summary": "s", "default": False, "why": "w"},
        NOBAR: {"type": "bool", "area": "look", "status": "look", "summary": "s", "default": False, "why": "w"},
        GAP: {"type": "int", "area": "look", "status": "look", "summary": "s", "default": 8, "why": "w"},
    },
    "presets": {
        "balanced": {"title": "Balanced", "summary": "s", "prefs": {P1: 1}},
        "lightweight": {"title": "Lightweight", "summary": "s", "prefs": {P1: 1}},
        "performance": {"title": "Performance", "summary": "s", "prefs": {}},
    },
    "look": {
        "sidebar-buttons": {"title": "Buttons", "summary": "s", "prefs": {LEFT: True}},
        "no-top-bar": {"title": "No bar", "summary": "s", "prefs": {LEFT: True, NOBAR: True}},
        "flat": {"title": "Flat", "summary": "s", "prefs": {GAP: 0}},
    },
}


class LookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "abcd1234.Default (release)"
        self.dir.mkdir()
        (self.dir / "prefs.js").write_text("", "utf-8")
        self.profile = Profile(name="Default (release)", path=self.dir, root=self.dir.parent)
        self.cat = catalog_mod.parse(RAW)

    def apply(self, preset, looks=()):
        plan = engine.plan(self.profile, self.cat.preset(preset, None, looks), self.cat)
        return engine.apply(plan, self.cat)

    def test_looks_combine_and_overlap(self):
        pr = self.cat.preset("balanced", None, ("sidebar-buttons", "no-top-bar", "flat"))
        self.assertEqual(pr.prefs, {P1: 1, LEFT: True, NOBAR: True, GAP: 0})
        self.assertEqual(pr.looks, ("sidebar-buttons", "no-top-bar", "flat"))

    def test_looks_are_recorded_and_dropped(self):
        self.apply("performance", ("flat",))
        self.assertEqual(PrefsFile.load(self.dir / "user.js").values(), {GAP: 0})
        self.assertEqual(engine.load_state(self.profile).looks, ["flat"])
        self.apply("balanced")
        self.assertEqual(PrefsFile.load(self.dir / "user.js").values(), {P1: 1})
        self.assertEqual(engine.load_state(self.profile).looks, [])

    def test_unknown_look(self):
        with self.assertRaises(KeyError):
            self.cat.preset("balanced", None, ("sparkly",))

    def test_clashing_looks_are_rejected_by_validation(self):
        bad = json.loads(json.dumps(RAW))
        bad["look"]["other"] = {"title": "x", "summary": "s", "prefs": {LEFT: False}}
        with self.assertRaises(ValueError):
            catalog_mod.parse(bad)

    def test_old_state_without_looks_still_loads(self):
        st = engine.State(preset="balanced", applied_at="x", zentune_version="0", created_user_js=True, backup="b")
        d = json.loads(st.to_json())
        d.pop("looks")
        self.assertEqual(engine.State.from_json(json.dumps(d)).looks, [])


class RealCatalogLookTests(unittest.TestCase):
    def test_look_values_differ_from_zen_and_are_not_locked(self):
        cat = catalog_mod.load()
        defaults = catalog_mod.zen_defaults()
        self.assertIn("no-top-bar", cat.looks)
        for key, look in cat.looks.items():
            for name, value in look.prefs.items():
                snap = defaults.get(name)
                self.assertIsNotNone(snap, f"{key}: {name} has no default in Zen")
                self.assertFalse(snap[1], f"{key}: {name} is locked")
                self.assertFalse(same_value(snap[0], value), f"{key}: {name} = Zen's default, so it does nothing")

    def test_no_top_bar_always_moves_the_buttons(self):
        cat = catalog_mod.load()
        for look in cat.looks.values():
            if look.prefs.get(NOBAR):
                self.assertIs(look.prefs.get(LEFT), True, look.key)


if __name__ == "__main__":
    unittest.main()
