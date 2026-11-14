"""Real-site sets, trusted sites in uBlock Origin, and per-site numbers in the report."""

import unittest

from zentune.bench import realweb, stats
from zentune.bench.runner import process_site


class FakeServer:
    port = 8123


class SiteTests(unittest.TestCase):
    def test_local_pages_point_at_the_workload_server(self):
        urls = realweb.site_urls("everyday", FakeServer())
        self.assertIn("http://localhost:8123/app/1", urls)
        self.assertFalse(any(u.startswith("local:") for u in urls))
        self.assertEqual(realweb.site_urls("news", FakeServer()), realweb.REAL_SITES)

    def test_trusted_hosts_drop_www_and_repeats(self):
        hosts = realweb.trusted_hosts(["https://www.google.com/search?q=x", "https://google.com/",
                                       "http://localhost:8123/app/1", "https://claude.ai/"])
        self.assertEqual(hosts, ["google.com", "localhost", "claude.ai"])

    def test_process_site(self):
        self.assertEqual(process_site({"type": "webIsolated", "origin": "https://google.com"}), "google.com")
        self.assertEqual(process_site({"type": "webIsolated", "origin": "webIsolated=https://claude.ai^x=1"}), "claude.ai")
        self.assertEqual(process_site({"type": "webIsolated", "origin": "http://localhost"}), "localhost")
        self.assertIsNone(process_site({"type": "extension", "origin": "moz-extension://abc"}))
        self.assertIsNone(process_site({"type": "web", "origin": ""}))


class SiteStatsTests(unittest.TestCase):
    def session(self):
        return {"config": "c", "realweb": {
            "load_all_ms": 1000, "still_loading": 0,
            "net": {"requests": 30, "bytes": 3_000_000,
                    "other": {"requests": 5, "bytes": 0, "by_source": {"google.com": {"requests": 2, "bytes": 0}}},
                    "tabs": [{"url": "https://en.wikipedia.org/wiki/X", "site": "wikipedia.org", "opened": True,
                              "requests": 10, "bytes": 1_000_000},
                             {"url": "https://www.google.com/", "site": "google.com", "opened": True,
                              "requests": 15, "bytes": 2_000_000},
                             {"url": "about:blank", "site": "", "opened": False, "requests": 0, "bytes": 0}]},
            "cpu": {"cpu_pct": 50.0, "by_site": {"google.com": 20.0, "doubleclick.net": 5.0}},
            "memory": {"total": {"gecko": 0}, "by_site": {
                "wikipedia.org": {"count": 1, "gecko": 100 * 2**20},
                "google.com": {"count": 2, "gecko": 200 * 2**20},
                "doubleclick.net": {"count": 1, "gecko": 50 * 2**20}}}}}

    def test_per_site_metrics(self):
        m = stats.extract(self.session())
        self.assertEqual(m["realweb.site.google.com.requests"], 17)   # tab + service worker
        self.assertAlmostEqual(m["realweb.site.wikipedia.org.mb"], 1.0)
        self.assertAlmostEqual(m["realweb.site.google.com.mem"], 200)
        self.assertAlmostEqual(m["realweb.site._other.mem"], 50)
        self.assertAlmostEqual(m["realweb.site._other.cpu_pct"], 5.0)

    def test_old_results_list_tabs_in_reverse(self):
        rw = {"net": {"tabs": [{"url": "about:blank", "requests": 0, "bytes": 0},
                               {"url": "https://copilot.com/", "requests": 5, "bytes": 0},
                               {"url": "https://www.dailymail.co.uk/home", "requests": 9, "bytes": 0}]}}
        self.assertEqual([t["site"] for t in stats.realweb_tabs(rw)], ["dailymail.co.uk", "copilot.com"])

    def test_site_keys_are_registered(self):
        keys = stats.site_keys({"c": [self.session()]})
        self.assertIn("realweb.site.google.com.mem", keys)
        self.assertIn("realweb.site._other.cpu_pct", keys)
        self.assertNotIn("realweb.site._other.requests", keys)
        for k in keys:
            self.assertIn(k, stats.METRICS)


if __name__ == "__main__":
    unittest.main()
