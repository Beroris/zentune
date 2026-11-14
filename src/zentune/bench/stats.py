"""Turn raw session results into comparable metrics and a Markdown report.

Each configuration is compared with ``baseline`` using the median of its runs and an
exact two-sided Mann-Whitney U test (no assumption that the numbers are normally
distributed; with 5 runs against 5 the smallest possible p is 0.008). A difference is
reported as real only when p < 0.05 *and* the medians differ by more than the
noise floor given for the metric. Everything else is "no clear difference".
"""

from __future__ import annotations

import itertools
import json
import math
import statistics
from dataclasses import dataclass
from pathlib import Path

# metric -> (label, unit, lower_is_better, noise floor in % of baseline median)
METRICS: dict[str, tuple[str, str, bool, float]] = {}
# Metrics that describe rather than rank: a scroll that travels farther is not better or worse,
# just different. The report shows their change but no verdict.
NEUTRAL: set[str] = set()


def _metric(key: str, label: str, unit: str, lower_better: bool = True, noise: float = 3.0,
            neutral: bool = False) -> None:
    METRICS[key] = (label, unit, lower_better, noise)
    if neutral:
        NEUTRAL.add(key)


_metric("startup.first_paint_ms", "Startup: first paint", "ms", noise=5)
_metric("startup.session_restored_ms", "Startup: session restored", "ms", noise=5)
_metric("idle.cpu_pct", "Idle CPU (1 tab)", "% core", noise=10)
for _t in (5, 10, 20, 30):
    _metric(f"tabs.{_t}.cpu_pct", f"CPU with {_t} tabs (1 foreground)", "% core", noise=10)
    _metric(f"tabs.{_t}.processes", f"Processes with {_t} tabs", "count", noise=0)
    _metric(f"tabs.{_t}.load_ms", f"Opening background tabs up to {_t}: until all loaded", "ms", noise=5)
for _k, _t in (("lru", "to the oldest background tab"), ("recent", "between recent tabs")):
    _metric(f"switch.{_k}.median_ms", f"Tab switch {_t}: layers ready, median", "ms", noise=5)
    _metric(f"switch.{_k}.painted_median_ms", f"Tab switch {_t}: painted, median", "ms", noise=5)
    _metric(f"switch.{_k}.p90_ms", f"Tab switch {_t}: layers ready, 90th percentile", "ms", noise=5)
_metric("switch.pending_pct", "Tab switches that had to reload", "%", noise=0)
_metric("newtab.median_ms", "New tab on a new site, until loaded", "ms", noise=5)
_metric("scroll.p95_ms", "Scrolling: 95th percentile frame time", "ms", noise=5)
_metric("scroll.slow_pct", "Scrolling: frames over 1.5x vsync", "%", noise=0)
_metric("scroll.cpu_pct", "Scrolling CPU", "% core", noise=10)
_metric("scrollstress.p95_ms", "Scrolling under load: 95th percentile frame time", "ms", noise=5)
_metric("scrollstress.slow_pct", "Scrolling under load: frames over 1.5x vsync", "%", noise=0)
_metric("scrollstress.cpu_pct", "Scrolling under load: Zen CPU", "% core", noise=10)
_metric("scrollfeel.notch_px", "Scroll feel: distance of one wheel notch", "px", noise=3, neutral=True)
_metric("scrollfeel.notch_t90_ms", "Scroll feel: one notch, time to 90% of the distance", "ms", noise=5, neutral=True)
_metric("scrollfeel.notch_settle_ms", "Scroll feel: one notch, time until it stops", "ms", noise=5, neutral=True)
_metric("scrollfeel.flick_px", "Scroll feel: distance of 5 quick notches", "px", noise=3, neutral=True)
_metric("scrollfeel.flick_settle_ms", "Scroll feel: 5 quick notches, time until it stops", "ms", noise=5, neutral=True)
_metric("video.cpu_pct", "Video playback CPU", "% core", noise=10)
_metric("video.dropped_pct", "Video dropped frames", "%", noise=0)
_metric("realweb.load_ms", "Real sites: opening 8 at once, until all loaded", "ms", noise=5)
_metric("realweb.still_loading", "Real sites: tabs still loading after 60 s", "count", noise=0)
_metric("realweb.requests", "Real sites: network requests", "count", noise=5)
_metric("realweb.mb", "Real sites: data downloaded", "MB", noise=5)
_metric("realweb.cpu_pct", "Real sites: CPU with 8 sites open (1 foreground)", "% core", noise=10)
_metric("realweb.scroll_p95_ms", "Real sites: scrolling the first site, 95th percentile frame time", "ms", noise=5)
_metric("realweb.scroll_slow_pct", "Real sites: scrolling the first site, frames over 1.5x vsync", "%", noise=0)


_TWO_PART_SUFFIXES = {"co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "co.jp", "co.nz", "com.br"}


def _site_of_url(url: str) -> str:
    from urllib.parse import urlsplit
    host = urlsplit(url).hostname or ""
    parts = host.split(".")
    if len(parts) <= 2 or host.replace(".", "").isdigit():
        return host
    n = 3 if ".".join(parts[-2:]) in _TWO_PART_SUFFIXES else 2
    return ".".join(parts[-n:])


def realweb_tabs(rw: dict) -> list[dict]:
    """The tabs of the sites under test, in the order they were opened, each with its site
    (where it ended up, after redirects)."""
    tabs = (rw.get("net") or {}).get("tabs") or []
    if tabs and "site" not in tabs[0]:
        # Results from before 2026-11-14 list the tab strip: the start tab, then the sites in
        # reverse order (Zen inserts each background tab next to the current one).
        tabs = [dict(t, site=_site_of_url(t["url"])) for t in reversed(tabs[1:])]
    else:
        tabs = [t for t in tabs if t.get("opened")]
    return tabs


def site_keys(by_config: dict[str, list[dict]]) -> list[str]:
    """Per-site metrics for a realweb run: each site's own processes and the requests its tab
    made, plus everything in other sites' processes (embedded frames: ads, video players,
    sign-in widgets)."""
    sites: list[str] = []
    for sessions in by_config.values():
        for sess in sessions:
            for t in realweb_tabs(sess.get("realweb") or {}):
                if t["site"] and t["site"] not in sites:
                    sites.append(t["site"])
    keys = []
    for site in sites + ["_other"]:
        name = "other sites' processes (embedded frames)" if site == "_other" else site
        for k, label, unit, noise in (("mem", "memory", "MiB", 3), ("cpu_pct", "CPU", "% core", 10),
                                      ("requests", "network requests (tab and service worker)", "count", 5),
                                      ("mb", "data downloaded (tab and service worker)", "MB", 5)):
            if site == "_other" and k in ("requests", "mb"):
                continue
            key = f"realweb.site.{site}.{k}"
            if key not in METRICS:
                _metric(key, f"Real sites, {name}: {label}", unit, noise=noise)
            keys.append(key)
    return keys


def memory_keys(os_labels: list[str]) -> list[str]:
    labels = os_labels or ["gecko"]
    keys = []
    for lab in labels:
        nice = {"private_ws": "private working set", "working_set": "working set",
                "private_commit": "private bytes", "pss": "PSS", "rss": "RSS", "uss": "USS",
                "gecko": "Gecko-reported"}.get(lab, lab)
        for scope, title in (("idle", "Idle"), ("tabs.5", "5 tabs"), ("tabs.10", "10 tabs"),
                             ("tabs.20", "20 tabs"), ("tabs.30", "30 tabs"),
                             ("close.after_30s", "30 s after closing tabs"), ("video", "Video playing"),
                             ("realweb", "8 real sites")):
            key = f"{scope}.mem.{lab}"
            if key not in METRICS:
                _metric(key, f"Memory, {title} ({nice})", "MiB", noise=2)
            keys.append(key)
    return keys


def _pct(values: list[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return math.nan
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def extract(session: dict) -> dict[str, float]:
    """Flatten one session result into metric -> value."""
    m: dict[str, float] = {}
    if "error" in session:
        return m
    st = session.get("startup") or []
    warm = st[1:] if len(st) > 1 else st
    for key in ("first_paint_ms", "session_restored_ms"):
        vals = [x[key] for x in warm if x.get(key) is not None]
        if vals:
            m[f"startup.{key}"] = statistics.median(vals)

    def mem(prefix: str, snap: dict | None) -> None:
        if snap:
            for k, v in snap["total"].items():
                m[f"{prefix}.mem.{k}"] = v / 2**20

    if "idle" in session:
        m["idle.cpu_pct"] = session["idle"]["cpu"]["cpu_pct"]
        mem("idle", session["idle"]["memory"])
    for n, t in (session.get("tabs") or {}).items():
        m[f"tabs.{n}.cpu_pct"] = t["cpu"]["cpu_pct"]
        m[f"tabs.{n}.processes"] = t["memory"]["processes"]
        if t.get("load_all_ms") is not None:
            m[f"tabs.{n}.load_ms"] = t["load_all_ms"]
        mem(f"tabs.{n}", t["memory"])
    # Rendering numbers only count when frames came at the monitor's refresh rate (see scenario_scroll).
    rendering_ok = (session.get("scroll") or {}).get("vsync_ok", True)
    sw = [s for s in (session.get("switch") or {}).get("samples", []) if s.get("ms") is not None]
    for kind in ("lru", "recent"):
        rows = [s for s in sw if s.get("kind", "lru") == kind]
        if rows:
            times = [s["ms"] for s in rows]
            m[f"switch.{kind}.median_ms"] = statistics.median(times)
            m[f"switch.{kind}.p90_ms"] = _pct(times, 0.9)
            painted = [s["painted_ms"] for s in rows if s.get("painted_ms") is not None]
            if painted and rendering_ok:
                m[f"switch.{kind}.painted_median_ms"] = statistics.median(painted)
    if sw:
        m["switch.pending_pct"] = 100 * sum(1 for s in sw if s.get("pending")) / len(sw)
    if session.get("close"):
        mem("close.after_30s", session["close"].get("after_30s") or session["close"].get("after_5s"))
    nt = [s["ms"] for s in (session.get("newtab") or {}).get("samples", []) if s.get("ms")]
    if nt:
        m["newtab.median_ms"] = statistics.median(nt)
    sc = session.get("scroll")
    if sc and sc.get("intervals_ms") and rendering_ok:
        m["scroll.p95_ms"] = _pct(sc["intervals_ms"], 0.95)
        m["scroll.slow_pct"] = 100 * sc["slow_frames"] / len(sc["intervals_ms"])
        m["scroll.cpu_pct"] = sc["cpu_pct"]
    ss = session.get("scrollstress")
    if ss and ss.get("intervals_ms") and rendering_ok:
        m["scrollstress.p95_ms"] = _pct(ss["intervals_ms"], 0.95)
        m["scrollstress.slow_pct"] = 100 * ss["slow_frames"] / len(ss["intervals_ms"])
        m["scrollstress.cpu_pct"] = ss["cpu_pct"]
    sf = session.get("scrollfeel")
    if sf and rendering_ok:
        for k in ("notch_px", "notch_t90_ms", "notch_settle_ms", "flick_px", "flick_settle_ms"):
            if sf.get(k) is not None:
                m[f"scrollfeel.{k}"] = sf[k]
    rw = session.get("realweb")
    if rw and "cpu" in rw:
        if rw.get("load_all_ms") is not None:
            m["realweb.load_ms"] = rw["load_all_ms"]
        m["realweb.still_loading"] = rw.get("still_loading", 0)
        m["realweb.requests"] = rw["net"]["requests"]
        m["realweb.mb"] = rw["net"]["bytes"] / 1e6
        m["realweb.cpu_pct"] = rw["cpu"]["cpu_pct"]
        mem("realweb", rw.get("memory"))
        rw_tabs = realweb_tabs(rw)
        site_of = [t["site"] for t in rw_tabs]
        if site_of:
            mem_by_site = (rw.get("memory") or {}).get("by_site") or {}
            cpu_by_site = (rw.get("cpu") or {}).get("by_site") or {}
            memk = "private_ws" if any("private_ws" in v for v in mem_by_site.values()) else "gecko"
            other_mem, other_cpu = 0.0, 0.0
            for site, v in mem_by_site.items():
                if site in site_of:
                    m[f"realweb.site.{site}.mem"] = v.get(memk, 0) / 2**20
                else:
                    other_mem += v.get(memk, 0) / 2**20
            for site, v in cpu_by_site.items():
                if site in site_of:
                    m[f"realweb.site.{site}.cpu_pct"] = v
                else:
                    other_cpu += v
            m["realweb.site._other.mem"] = other_mem
            m["realweb.site._other.cpu_pct"] = other_cpu
            for site, t in zip(site_of, rw_tabs):
                m[f"realweb.site.{site}.requests"] = m.get(f"realweb.site.{site}.requests", 0) + t["requests"]
                m[f"realweb.site.{site}.mb"] = m.get(f"realweb.site.{site}.mb", 0) + t["bytes"] / 1e6
            by_source = ((rw.get("net") or {}).get("other") or {}).get("by_source") or {}
            for site in set(site_of):
                v = by_source.get(site)
                if v:
                    m[f"realweb.site.{site}.requests"] = m.get(f"realweb.site.{site}.requests", 0) + v["requests"]
                    m[f"realweb.site.{site}.mb"] = m.get(f"realweb.site.{site}.mb", 0) + v["bytes"] / 1e6
        sc = rw.get("scroll") or {}
        if sc.get("intervals_ms") and rendering_ok:
            m["realweb.scroll_p95_ms"] = _pct(sc["intervals_ms"], 0.95)
            m["realweb.scroll_slow_pct"] = 100 * sc["slow_frames"] / len(sc["intervals_ms"])
    v = session.get("video")
    if v and "cpu" in v:
        m["video.cpu_pct"] = v["cpu"]["cpu_pct"]
        m["video.dropped_pct"] = 100 * v["dropped"] / v["frames"] if v["frames"] else 0.0
        mem("video", v.get("memory"))
    return m


def mann_whitney_p(a: list[float], b: list[float]) -> float:
    """Exact two-sided p-value of the Mann-Whitney U test (normal approximation for large samples)."""
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return math.nan
    pooled = sorted((v, i) for i, v in enumerate(a + b))
    ranks = [0.0] * (n1 + n2)
    i = 0
    while i < len(pooled):
        j = i
        while j + 1 < len(pooled) and pooled[j + 1][0] == pooled[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[pooled[k][1]] = (i + j) / 2 + 1
        i = j + 1
    r1 = sum(ranks[:n1])
    u1 = r1 - n1 * (n1 + 1) / 2
    u = min(u1, n1 * n2 - u1)
    if math.comb(n1 + n2, n1) <= 200_000:
        all_ranks = ranks
        count = total = 0
        for combo in itertools.combinations(range(n1 + n2), n1):
            uu = sum(all_ranks[c] for c in combo) - n1 * (n1 + 1) / 2
            if min(uu, n1 * n2 - uu) <= u + 1e-9:
                count += 1
            total += 1
        return min(1.0, count / total)
    mu = n1 * n2 / 2
    sigma = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    z = (abs(u1 - mu) - 0.5) / sigma
    return math.erfc(z / math.sqrt(2))


@dataclass
class Comparison:
    metric: str
    config: str
    n: int
    median: float
    q1: float
    q3: float
    base_median: float | None
    delta_pct: float | None
    p: float | None
    verdict: str   # better | worse | no clear difference | baseline | n/a


def load_results(folder: Path) -> tuple[dict, dict[str, list[dict]]]:
    meta = json.loads((folder / "run.json").read_text("utf-8"))
    by_config: dict[str, list[dict]] = {}
    for f in sorted(folder.glob("*.json")):
        if f.name == "run.json":
            continue
        s = json.loads(f.read_text("utf-8"))
        by_config.setdefault(s["config"], []).append(s)
    return meta, by_config


def compare(by_config: dict[str, list[dict]], metrics: list[str], reference: str = "baseline") -> list[Comparison]:
    values = {c: [extract(s) for s in sessions] for c, sessions in by_config.items()}
    base = values.get(reference, [])
    out = []
    for metric in metrics:
        label, unit, lower_better, noise = METRICS[metric]
        bvals = [v[metric] for v in base if metric in v]
        bmed = statistics.median(bvals) if bvals else None
        for config, rows in values.items():
            vals = [v[metric] for v in rows if metric in v]
            if not vals:
                continue
            med = statistics.median(vals)
            if config == reference or bmed is None:
                out.append(Comparison(metric, config, len(vals), med, _pct(vals, .25), _pct(vals, .75),
                                      bmed, None, None, "baseline" if config == reference else "n/a"))
                continue
            delta = (med - bmed) / bmed * 100 if bmed else (0.0 if med == bmed else math.inf)
            p = mann_whitney_p(vals, bvals)
            verdict = "no clear difference"
            if metric not in NEUTRAL and p < 0.05 and (abs(delta) > noise or (bmed == 0 and med != 0)):
                verdict = "better" if (delta < 0) == lower_better else "worse"
            out.append(Comparison(metric, config, len(vals), med, _pct(vals, .25), _pct(vals, .75),
                                  bmed, delta, p, verdict))
    return out


def _fmt(x: float | None, unit: str) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    if unit in ("MiB", "ms", "px"):
        return f"{x:,.0f}" if abs(x) >= 100 else f"{x:.1f}"
    if unit == "count":
        return f"{x:.0f}"
    return f"{x:.2f}"


def _extensions_row(by_config: dict, configs: list[str]) -> str:
    """The extensions each configuration's sessions found active (checked every session)."""
    parts = []
    for c in configs:
        seen = next((s["extensions"] for s in by_config[c] if "extensions" in s), None)
        if seen is None:
            continue
        names = [f"{a['name']} {a['version']}" for a in seen if a.get("active")]
        parts.append(f"{c}: {', '.join(names) or 'none'}")
    return "; ".join(parts) or "not recorded"


def report(folder: Path, reference: str = "baseline") -> str:
    meta, by_config = load_results(folder)
    mem_keys = memory_keys(meta.get("os_memory_metrics", []))
    metrics = [k for k in METRICS if ".mem." not in k and not k.startswith("realweb.site.")] + mem_keys
    metrics += site_keys(by_config)
    comps = compare(by_config, metrics, reference)
    configs = [reference] + [c["name"] for c in meta["configs"] if c["name"] != reference]
    configs = [c for c in configs if c in by_config]
    errors = {c: sum(1 for s in by_config[c] if "error" in s) for c in configs}
    off_vsync = {c: sum(1 for s in by_config[c] if (s.get("scroll") or {}).get("vsync_ok") is False)
                 for c in configs}

    env = next((s.get("env") for ss in by_config.values() for s in ss if s.get("env")), {}) or {}
    host = meta.get("host", {})
    lines = [f"# Benchmark: {folder.name}", ""]
    lines += [
        "| | |", "|---|---|",
        f"| Zen | {env.get('app', meta['zen'].get('version'))} (Firefox {env.get('platform', '?')}, build {env.get('buildID', meta['zen'].get('build_id'))}) |",
        f"| OS | {host.get('platform', '?')} |",
        f"| CPU | {host.get('cpu', env.get('cpuName', '?'))} ({host.get('cores', '?')} cores / {host.get('threads', env.get('cpuCount', '?'))} threads) |",
        f"| RAM | {host.get('ram_gb', '?')} GB |",
        f"| GPU | {env.get('gpu', '?')} (driver {env.get('gpuDriver', '?')}), compositor {env.get('compositor', '?')} |",
        f"| Display | " + ", ".join(f"{m['w']}x{m['h']} @ {m['refreshRate']} Hz" for m in env.get("monitors", [])) + " |",
        f"| Power plan | {host.get('power_plan', '?')} |",
        f"| Extensions | {_extensions_row(by_config, configs)} |",
        f"| Workload | ZenTune offline workload v{meta['workload_version']}, scenarios: {', '.join(meta['scenarios'])} |",
        f"| Runs | {meta['runs']} per configuration, interleaved; failed sessions: " +
        ", ".join(f"{c} {n}" for c, n in errors.items()) + " |",
        f"| Rendering check | sessions whose frames didn't match the monitor's refresh rate (their scrolling "
        f"and paint timings are left out): " + ", ".join(f"{c} {n}" for c, n in off_vsync.items()) + " |",
        f"| ZenTune | {meta['zentune_version']} |", "",
        f"Medians over runs, with the interquartile range in brackets. Δ is the change of the median "
        f"against **{reference}**; p is the exact two-sided Mann-Whitney U test. A result counts only when "
        f"p < 0.05 and Δ is bigger than the metric's noise floor. Scroll-feel rows describe the motion "
        f"and get no verdict.", "",
    ]
    if "realweb" in meta.get("scenarios", []):
        lines += ["The real-sites rows load live websites, so ads and page content differ from run to "
                  "run, and they are noisier than the offline rows.", ""]
        if meta.get("realweb_sites"):
            lines += [f"Real sites: the `{meta['realweb_sites']}` set. Per-site rows count the processes "
                      "Fission gave that site and the requests its tab made. A site's processes include "
                      "its frames embedded in other sites' pages; frames from other sites (ads, video "
                      "players, sign-in widgets) are under \"other sites' processes\".", ""]
    for c in meta["configs"]:
        parts = [f"`{k}={json.dumps(v)}`" for k, v in c["prefs"].items()]
        parts += [f"extension `{Path(e).name}`" for e in c.get("extensions", [])]
        if c.get("trust_sites"):
            parts.append("the real sites trusted in uBlock Origin (it is off for them)")
        if parts:
            lines.append(f"**{c['name']}**: " + ", ".join(parts))
    lines.append("")
    head = "| Metric | " + " | ".join(configs) + " |"
    lines += [head, "|---" * (len(configs) + 1) + "|"]
    by_metric: dict[str, dict[str, Comparison]] = {}
    for comp in comps:
        by_metric.setdefault(comp.metric, {})[comp.config] = comp
    for metric in metrics:
        row = by_metric.get(metric)
        if not row:
            continue
        label, unit, _, _ = METRICS[metric]
        cells = []
        for c in configs:
            comp = row.get(c)
            if comp is None:
                cells.append("–")
                continue
            cell = f"{_fmt(comp.median, unit)} [{_fmt(comp.q1, unit)}–{_fmt(comp.q3, unit)}]"
            if comp.delta_pct is not None:
                mark = {"better": " **better**", "worse": " **worse**"}.get(comp.verdict, "")
                cell += f"<br>Δ {comp.delta_pct:+.1f}%, p={comp.p:.3f}{mark}"
            cells.append(cell)
        lines.append(f"| {label} ({unit}) | " + " | ".join(cells) + " |")
    lines.append("")
    return "\n".join(lines)
