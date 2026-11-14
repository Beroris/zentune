"""The catalogue must agree with the Zen build it was checked against, and the
generated docs and configs must be up to date."""

import tempfile
import unittest
from pathlib import Path

from zentune import catalog as catalog_mod
from zentune import docgen
from zentune.engine import snapshot_platform
from zentune.prefsfile import PrefsFile, same_value, value_type

ROOT = Path(__file__).resolve().parent.parent


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.cat = catalog_mod.load()
        self.defaults = catalog_mod.zen_defaults()
        # The snapshot comes from one OS. A pref limited to other OSes has a different default
        # there (browser.tabs.unloadOnLowMemory is true on Windows, false on Linux).
        here = snapshot_platform()
        self.checkable = {n for n, p in self.cat.prefs.items() if here in p.platforms}

    def test_presets_exist(self):
        self.assertEqual(tuple(self.cat.presets), catalog_mod.PRESET_ORDER)

    def test_defaults_match_the_snapshot(self):
        for name, info in self.cat.prefs.items():
            if name not in self.checkable:
                continue
            snap = self.defaults.get(name)
            if snap is None:
                self.assertIsNone(info.default, f"{name}: catalogue gives a default the snapshot doesn't have")
                continue
            self.assertEqual(value_type(snap[0]), info.type, name)
            self.assertTrue(same_value(info.default, snap[0]), f"{name}: catalogue {info.default!r} vs Zen {snap[0]!r}")

    def test_preset_values_differ_from_default_and_are_not_locked(self):
        for key, preset in self.cat.presets.items():
            for name, value in preset.prefs.items():
                if name not in self.checkable:
                    self.assertFalse(same_value(self.cat.prefs[name].default, value),
                                     f"{key}: {name} = its default on {self.cat.prefs[name].platforms}")
                    continue
                snap = self.defaults.get(name)
                self.assertIsNotNone(snap, f"{key}: {name} has no default in Zen; it may not exist")
                self.assertFalse(snap[1], f"{key}: {name} is locked by Zen")
                self.assertFalse(same_value(snap[0], value), f"{key}: {name} = default, so it does nothing")

    def test_included_prefs_have_evidence(self):
        for info in self.cat.prefs.values():
            if info.status == "included":
                self.assertTrue(info.evidence.strip(), f"{info.name} is in a preset without evidence")
                self.assertTrue(info.tradeoff.strip(), f"{info.name} has no tradeoff written down")

    def test_platform_limited_prefs_name_real_platforms(self):
        for info in self.cat.prefs.values():
            self.assertTrue(info.platforms, info.name)
            self.assertLessEqual(set(info.platforms), {"windows", "macos", "linux"}, info.name)

    def test_security_watch_list_is_not_in_presets(self):
        for preset in self.cat.presets.values():
            self.assertFalse(set(preset.prefs) & set(self.cat.security))


class GeneratedFilesTests(unittest.TestCase):
    def test_generated_files_are_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            for f in docgen.write_all(Path(tmp)):
                rel = f.relative_to(tmp)
                committed = ROOT / rel
                self.assertTrue(committed.exists(), f"{rel} missing; run python -m zentune.docgen")
                self.assertEqual(committed.read_text("utf-8"), f.read_text("utf-8"),
                                 f"{rel} is out of date; run python -m zentune.docgen")

    def test_exported_configs_parse(self):
        cat = catalog_mod.load()
        for key in catalog_mod.PRESET_ORDER:
            from zentune.cli import render_user_js
            pf = PrefsFile.parse(render_user_js(cat, key))
            self.assertEqual(pf.errors, [])
            self.assertEqual(pf.values(), cat.presets[key].prefs)


if __name__ == "__main__":
    unittest.main()
