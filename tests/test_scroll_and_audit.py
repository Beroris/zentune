"""Scroll feels (applied together with a preset) and content-blocker detection."""

import json
import tempfile
import unittest
from pathlib import Path

from zentune import catalog as catalog_mod
from zentune import engine
from zentune.audit import UBLOCK_ORIGIN, content_blockers
from zentune.prefsfile import PrefsFile, same_value
from zentune.profiles import Profile

FEEL = "general.smoothScroll.msdPhysics.enabled"   # bool, true in Zen
DIST = "mousewheel.default.delta_multiplier_y"      # int, 200 in Zen
P1 = "dom.ipc.processPrelaunch.fission.number"

RAW = {
    "meta": {"verified_on": "test", "zen_version": "1.24.1b"},
    "prefs": {
        P1: {"type": "int", "area": "memory", "summary": "s", "default": 3, "why": "w"},
        FEEL: {"type": "bool", "area": "scrolling", "status": "feel", "summary": "s", "default": True, "why": "w"},
        DIST: {"type": "int", "area": "scrolling", "status": "feel", "summary": "s", "default": 200, "why": "w"},
    },
    "presets": {
        "balanced": {"title": "Balanced", "summary": "s", "prefs": {P1: 1}},
        "lightweight": {"title": "Lightweight", "summary": "s", "prefs": {P1: 1}},
        "performance": {"title": "Performance", "summary": "s", "prefs": {}},
    },
    "scroll": {
        "instant": {"title": "Instant", "summary": "s", "prefs": {FEEL: False, DIST: 275}},
        "sharp": {"title": "Sharp", "summary": "s", "prefs": {FEEL: False}},
    },
}


class ScrollFeelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "abcd1234.Default (release)"
        self.dir.mkdir()
        (self.dir / "prefs.js").write_text('user_pref("some.unrelated.pref", 12);\n', "utf-8")
        self.profile = Profile(name="Default (release)", path=self.dir, root=self.dir.parent)
        self.cat = catalog_mod.parse(RAW)

    def apply(self, preset, scroll=None):
        plan = engine.plan(self.profile, self.cat.preset(preset, scroll), self.cat)
        return engine.apply(plan, self.cat)

    def test_feel_is_combined_with_preset_and_recorded(self):
        self.apply("balanced", "instant")
        values = PrefsFile.load(self.dir / "user.js").values()
        self.assertEqual(values, {P1: 1, FEEL: False, DIST: 275})
        self.assertEqual(engine.load_state(self.profile).scroll, "instant")

    def test_feel_with_empty_preset(self):
        self.apply("performance", "sharp")
        self.assertEqual(PrefsFile.load(self.dir / "user.js").values(), {FEEL: False})

    def test_reapply_without_feel_drops_it_and_restore_cleans_up(self):
        self.apply("balanced", "instant")
        self.apply("balanced")
        self.assertEqual(PrefsFile.load(self.dir / "user.js").values(), {P1: 1})
        self.assertIsNone(engine.load_state(self.profile).scroll)
        engine.restore(self.profile)
        self.assertFalse((self.dir / "user.js").exists())

    def test_zen_feel_means_no_feel(self):
        self.assertIs(self.cat.preset("balanced", "zen"), self.cat.presets["balanced"])

    def test_unknown_feel(self):
        with self.assertRaises(KeyError):
            self.cat.preset("balanced", "wobbly")

    def test_feel_prefs_must_be_marked_feel_and_not_in_presets(self):
        bad = json.loads(json.dumps(RAW))
        bad["presets"]["balanced"]["prefs"][DIST] = 300
        with self.assertRaises(ValueError):
            catalog_mod.parse(bad)
        bad = json.loads(json.dumps(RAW))
        bad["prefs"][DIST]["status"] = "included"
        with self.assertRaises(ValueError):
            catalog_mod.parse(bad)


class RealCatalogFeelTests(unittest.TestCase):
    def test_feel_values_differ_from_zen_and_are_not_locked(self):
        cat = catalog_mod.load()
        defaults = catalog_mod.zen_defaults()
        self.assertTrue(cat.scroll_feels)
        for key, feel in cat.scroll_feels.items():
            self.assertTrue(feel.prefs, key)
            for name, value in feel.prefs.items():
                snap = defaults.get(name)
                self.assertIsNotNone(snap, f"{key}: {name} has no default in Zen")
                self.assertFalse(snap[1], f"{key}: {name} is locked")
                self.assertFalse(same_value(snap[0], value), f"{key}: {name} = Zen's default, so it does nothing")


class ContentBlockerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.profile = Profile(name="p", path=self.dir, root=self.dir.parent)

    def write(self, addons):
        (self.dir / "extensions.json").write_text(json.dumps({"schemaVersion": 37, "addons": addons}), "utf-8")

    def test_finds_active_ublock_origin(self):
        self.write([{"id": UBLOCK_ORIGIN, "type": "extension", "active": True, "userDisabled": False, "version": "1.76.0"},
                    {"id": "formautofill@mozilla.org", "type": "extension", "active": True}])
        self.assertEqual(content_blockers(self.profile),
                         [{"id": UBLOCK_ORIGIN, "name": "uBlock Origin", "version": "1.76.0", "active": True}])

    def test_disabled_blocker_is_not_active(self):
        self.write([{"id": UBLOCK_ORIGIN, "type": "extension", "active": False, "userDisabled": True, "version": "1"}])
        self.assertFalse(content_blockers(self.profile)[0]["active"])

    def test_no_or_broken_extensions_json(self):
        self.assertEqual(content_blockers(self.profile), [])
        (self.dir / "extensions.json").write_text("{not json", "utf-8")
        self.assertEqual(content_blockers(self.profile), [])


if __name__ == "__main__":
    unittest.main()
