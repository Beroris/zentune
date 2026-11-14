"""What the glass look costs: compact mode with the sidebar held open over the page, glass on vs off.

Each session: a fresh copy of a warmed template, started once and quit (see run_session), then
started again; the scroll page loaded; the compact sidebar held open; CPU with the page still for
10 s, then a 60-notch wheel scroll with every frame recorded. Interleaved, 6 sessions each.
"""
import json
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

from zentune import catalog as catalog_mod
from zentune.bench import stats
from zentune.bench.runner import (ENV_JS, Browser, KeepAwake, WorkloadServer, cpu_window, find_zen,
                                  make_template, record_wheel_scroll, write_user_js)

OUT = Path(sys.argv[1])
RUNS = int(sys.argv[2]) if len(sys.argv) > 2 else 6
OUT.mkdir(parents=True, exist_ok=True)
cat = catalog_mod.load()
compact = {"zen.view.compact.enable-at-startup": True, "zen.view.compact.hide-tabbar": True,
           "zen.view.compact.hide-toolbar": False, "zen.welcome-screen.seen": True}
CONFIGS = {"compact": dict(compact), "compact-glass": {**compact, **cat.looks["glass"].prefs}}


def log(msg):
    print(time.strftime("[%H:%M:%S]"), msg, flush=True)


def by_type(before, after, wall):
    out = {}
    prev = {p["pid"]: p for p in before}
    for p in after:
        d = max(int(p["cpu"]) - int(prev.get(p["pid"], {"cpu": 0})["cpu"]), 0)
        out[p["type"]] = out.get(p["type"], 0) + d / (wall * 1e9) * 100
    return out


def session(binary, template, workdir, server, name, prefs, r):
    prof = workdir / f"s-{name}-{r}"
    shutil.copytree(template, prof)
    write_user_js(prof, prefs)
    b = Browser(binary, prof, log=workdir / "zen.log")
    b.start(); time.sleep(8); b.quit(); time.sleep(2)
    b = Browser(binary, prof, log=workdir / "zen.log")
    b.start()
    try:
        env = b.chrome_async(ENV_JS)
        refresh = (env.get("monitors") or [{}])[0].get("refreshRate")
        b.m.set_window_rect(1280, 860)
        b.chrome("window.focus();")
        b.focus_selected_tab()
        b.m.navigate(server.url(0, "/scroll"))
        shown = b.chrome("""const t = document.getElementById('navigator-toolbox');
            t.setAttribute('zen-has-hover', 'true');
            return document.documentElement.getAttribute('zen-compact-mode');""")
        time.sleep(3)
        if r == 0:
            import base64
            png = b.m.send("WebDriver:TakeScreenshot", {"full": False, "hash": False, "scroll": False})
            (OUT / f"{name}.png").write_bytes(base64.b64decode(png["value"] if isinstance(png, dict) else png))
            b.m.set_context("content")
        still = cpu_window(b, 10)
        before = b.procs(); t0 = time.perf_counter()
        sc = record_wheel_scroll(b, 60, refresh, log, label=f"{name} scroll")
        types = by_type(before, b.procs(), time.perf_counter() - t0)
        return {"config": name, "run": r, "compact_mode": shown, "refresh": refresh,
                "still_cpu": still, "scroll": sc, "scroll_cpu_by_type": types}
    finally:
        b.quit()
        shutil.rmtree(prof, ignore_errors=True)


def main():
    binary = find_zen()
    workdir = Path(tempfile.mkdtemp(prefix="zentune-bench-"))
    rows = []
    try:
        with KeepAwake(), WorkloadServer(workdir / "media", None) as server:
            template = make_template(binary, workdir, server, log)
            for r in range(RUNS):
                names = list(CONFIGS) if r % 2 == 0 else list(reversed(CONFIGS))
                for name in names:
                    log(f"run {r + 1}/{RUNS}: {name}")
                    try:
                        rows.append(session(binary, template, workdir, server, name, CONFIGS[name], r))
                    except Exception as exc:
                        log(f"  FAILED: {exc!r}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    (OUT / "sessions.json").write_text(json.dumps(rows, indent=1), "utf-8")

    def metric(row, key):
        sc = row["scroll"]
        iv = sc["intervals_ms"]
        return {"scroll_p95_ms": stats._pct(iv, .95) if iv else None,
                "scroll_slow_pct": 100 * sc["slow_frames"] / len(iv) if iv else None,
                "scroll_cpu_pct": sc["cpu_pct"],
                "scroll_gpu_pct": row["scroll_cpu_by_type"].get("gpu", 0),
                "still_cpu_pct": row["still_cpu"]["cpu_pct"],
                "still_gpu_pct": row["still_cpu"]["by_type"].get("gpu", 0)}[key]
    lines = ["| Metric | compact | compact + glass | Δ | p |", "|---|---|---|---|---|"]
    for key in ("scroll_p95_ms", "scroll_slow_pct", "scroll_cpu_pct", "scroll_gpu_pct", "still_cpu_pct", "still_gpu_pct"):
        a = [metric(x, key) for x in rows if x["config"] == "compact"]
        g = [metric(x, key) for x in rows if x["config"] == "compact-glass"]
        a = [v for v in a if v is not None]; g = [v for v in g if v is not None]
        if not a or not g:
            continue
        ma, mg = statistics.median(a), statistics.median(g)
        d = (mg - ma) / ma * 100 if ma else float("nan")
        lines.append(f"| {key} | {ma:.2f} [{min(a):.2f}–{max(a):.2f}] | {mg:.2f} [{min(g):.2f}–{max(g):.2f}] | "
                     f"{d:+.1f}% | {stats.mann_whitney_p(g, a):.3f} |")
    (OUT / "summary.md").write_text("\n".join(lines) + "\n", "utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
