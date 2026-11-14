import unittest

from zentune.bench.stats import compare, extract, mann_whitney_p
from zentune.bench.cli import parse_config, parse_value
from zentune import catalog as catalog_mod


class MannWhitneyTests(unittest.TestCase):
    def test_complete_separation_5v5(self):
        # Only 2 of the C(10,5)=252 arrangements are this extreme (one in each direction).
        self.assertAlmostEqual(mann_whitney_p([1, 2, 3, 4, 5], [6, 7, 8, 9, 10]), 2 / 252)

    def test_identical_samples(self):
        self.assertAlmostEqual(mann_whitney_p([1, 2, 3], [1, 2, 3]), 1.0)

    def test_ties_and_symmetry(self):
        a, b = [1, 1, 2, 3, 3], [2, 3, 4, 4, 5]
        self.assertAlmostEqual(mann_whitney_p(a, b), mann_whitney_p(b, a))
        self.assertLess(mann_whitney_p(a, b), 0.2)

    def test_large_samples_use_normal_approximation(self):
        a = list(range(40))
        b = [x + 20 for x in range(40)]
        p = mann_whitney_p(a, b)
        self.assertGreater(p, 0)
        self.assertLess(p, 0.01)


def session(config, idle_cpu, mem_mib):
    return {"config": config, "run": 0,
            "startup": [{"first_paint_ms": 900}, {"first_paint_ms": 800}],
            "idle": {"cpu": {"cpu_pct": idle_cpu},
                     "memory": {"processes": 9, "total": {"gecko": mem_mib * 2**20}, "by_type": {}}}}


class CompareTests(unittest.TestCase):
    def test_extract_uses_warm_starts(self):
        m = extract(session("baseline", 1.0, 500))
        self.assertEqual(m["startup.first_paint_ms"], 800)
        self.assertEqual(m["idle.mem.gecko"], 500)

    def test_failed_session_contributes_nothing(self):
        self.assertEqual(extract({"config": "x", "error": "boom"}), {})

    def test_verdicts(self):
        from zentune.bench.stats import memory_keys
        memory_keys([])
        data = {"baseline": [session("baseline", 1.0, m) for m in (500, 502, 498, 501, 499)],
                "lean": [session("lean", 1.0, m) for m in (450, 452, 448, 451, 449)],
                "same": [session("same", 1.0, m) for m in (500, 503, 497, 501, 499)]}
        comps = {(c.metric, c.config): c for c in compare(data, ["idle.mem.gecko", "idle.cpu_pct"])}
        self.assertEqual(comps[("idle.mem.gecko", "lean")].verdict, "better")
        self.assertEqual(comps[("idle.mem.gecko", "same")].verdict, "no clear difference")
        self.assertEqual(comps[("idle.cpu_pct", "lean")].verdict, "no clear difference")


class ConfigParsingTests(unittest.TestCase):
    def test_values(self):
        self.assertIs(parse_value("true"), True)
        self.assertEqual(parse_value("-3"), -3)
        self.assertEqual(parse_value('"7"'), "7")
        self.assertEqual(parse_value("abc"), "abc")

    def test_named_config(self):
        cat = catalog_mod.load()
        c = parse_config("lean:a.b=1,c.d=false", cat)
        self.assertEqual((c.name, c.prefs), ("lean", {"a.b": 1, "c.d": False}))
        self.assertEqual(parse_config("baseline", cat).prefs, {})
        with self.assertRaises(ValueError):
            parse_config("nonsense", cat)


if __name__ == "__main__":
    unittest.main()
