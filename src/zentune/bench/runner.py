"""Drive Zen through the benchmark scenarios and record raw measurements.

One *session* = one fresh copy of a warmed-up template profile, one configuration
(baseline, a preset, or single prefs), one launch of Zen, all scenarios in order,
then quit. Sessions for different configurations are interleaved (A B C A B C ...)
so that slow drift on the machine, such as thermals or background updates, spreads
evenly across them instead of favouring whichever ran first.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .. import __version__
from ..prefsfile import PrefValue, format_statement
from . import procstats, realweb
from .marionette import Marionette, MarionetteError
from .workload import SITES, WORKLOAD_VERSION, WorkloadServer

# Prefs every benchmark profile gets, whatever configuration is being tested. Each one
# either makes automation possible or removes a source of run-to-run noise that no
# ZenTune preset touches.
BENCH_PREFS: dict[str, PrefValue] = {
    # Marionette normally applies ~100 "recommended" test prefs, including turning OFF
    # tab unloading, process priority management, background thread priority and window
    # occlusion tracking. That would invalidate every CPU and memory number, so: off.
    "remote.prefs.recommended": False,
    "zen.welcome-screen.seen": True,
    "browser.shell.checkDefaultBrowser": False,
    "browser.startup.homepage_override.mstone": "ignore",
    "startup.homepage_welcome_url": "about:blank",
    "startup.homepage_welcome_url.additional": "",
    "browser.startup.page": 0,
    "browser.startup.homepage": "about:blank",
    "browser.newtabpage.enabled": False,
    "app.update.disabledForTesting": True,   # honoured only while automation is active
    "browser.tabs.warnOnClose": False,
    "browser.warnOnQuit": False,
    "browser.sessionstore.resume_from_crash": False,
    "toolkit.startup.max_resumed_crashes": -1,
    "network.dns.localDomains": ",".join(SITES),
    # Windows stops painting a window it thinks is covered by other windows. The benchmark
    # window stands for the window you are looking at, so it must never count as covered,
    # even if another app overlaps it. This changes nothing for a window that is visible.
    "widget.windows.window_occlusion_tracking.enabled": False,
    # Extensions under test must not update themselves in the middle of a run.
    "extensions.update.enabled": False,
}


@dataclass
class Durations:
    settle_after_start: float = 30
    idle_window: float = 60
    tab_steps: tuple[int, ...] = (5, 10, 20, 30)
    tab_settle: float = 20
    tab_cpu_window: float = 30
    switches: int = 30
    close_waits: tuple[float, ...] = (5, 30)
    new_tabs: int = 6
    scroll_ticks: int = 40
    video_window: float = 30
    startup_repeats: int = 3


QUICK = Durations(settle_after_start=8, idle_window=10, tab_steps=(5, 10), tab_settle=6, tab_cpu_window=8,
                  switches=8, close_waits=(5,), new_tabs=2, scroll_ticks=12, video_window=8, startup_repeats=1)

# About 5 minutes a session: enough repeats per session for stable medians, short enough
# to run every configuration five times in an evening.
MEDIUM = Durations(settle_after_start=30, idle_window=30, tab_steps=(10, 30), tab_settle=20, tab_cpu_window=20,
                   switches=20, close_waits=(5, 30), new_tabs=6, scroll_ticks=40, video_window=20, startup_repeats=2)

ALL_SCENARIOS = ("startup", "idle", "tabs", "switch", "close", "newtab", "scroll", "video")
# Not run unless asked for: realweb needs the internet; the scroll ones are for scroll prefs.
OPTIONAL_SCENARIOS = ("scrollfeel", "scrollstress", "realweb")


# ---- finding Zen ------------------------------------------------------------------------------

def find_zen() -> Path | None:
    candidates: list[Path] = []
    if sys.platform.startswith("win"):
        for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if base:
                candidates += [Path(base) / "Zen Browser" / "zen.exe", Path(base) / "Programs" / "Zen Browser" / "zen.exe"]
    elif sys.platform == "darwin":
        candidates += [Path("/Applications/Zen.app/Contents/MacOS/zen"),
                       Path("/Applications/Zen Browser.app/Contents/MacOS/zen"),
                       Path.home() / "Applications/Zen.app/Contents/MacOS/zen"]
    else:
        found = shutil.which("zen") or shutil.which("zen-browser")
        if found:
            candidates.append(Path(found))
        candidates += [Path("/opt/zen/zen"), Path("/opt/zen-browser/zen"), Path("/usr/lib/zen/zen")]
    return next((c for c in candidates if c.exists()), None)


def read_application_ini(binary: Path) -> dict[str, str]:
    for d in (binary.parent, binary.parent.parent / "Resources"):
        ini = d / "application.ini"
        if ini.exists():
            info = {}
            for line in ini.read_text("utf-8", errors="replace").splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    info.setdefault(k.strip(), v.strip())
            return info
    return {}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ---- one browser instance ------------------------------------------------------------------------

PROCINFO_JS = """
const done = arguments[arguments.length - 1];
ChromeUtils.requestProcInfo().then(i => done([
  {pid: i.pid, type: 'browser', memory: i.memory, cpu: i.cpuTime},
  ...i.children.map(c => ({pid: c.pid, type: c.type, origin: c.origin || "", memory: c.memory, cpu: c.cpuTime}))
]), e => done({error: String(e)}));
"""

STARTUP_JS = """
const s = Services.startup.getStartupInfo();
const t = k => (s[k] && s[k].getTime) ? s[k].getTime() : null;
return {process: t('process'), main: t('main'), firstPaint: t('firstPaint2') ?? t('firstPaint'),
        sessionRestored: t('sessionRestored'), now: Date.now()};
"""

ENV_JS = """
const done = arguments[arguments.length - 1];
(async () => {
  const gfx = Cc["@mozilla.org/gfx/info;1"].getService(Ci.nsIGfxInfo);
  let monitors = []; try { monitors = gfx.getMonitors(); } catch (e) {}
  let addons = [];
  try {
    const {AddonManager} = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
    addons = (await AddonManager.getAllAddons())
      .filter(a => a.type == "extension" && a.isActive && !a.isSystem && !a.isBuiltin)
      .map(a => a.id + " " + a.version);
  } catch (e) { addons = ["(could not list: " + e + ")"]; }
  const sys = k => { try { return Services.sysinfo.getProperty(k); } catch (e) { return null; } };
  done({app: Services.appinfo.version, platform: Services.appinfo.platformVersion,
        buildID: Services.appinfo.appBuildID, os: Services.appinfo.OS, abi: Services.appinfo.XPCOMABI,
        gpu: gfx.adapterDescription, gpuDriver: gfx.adapterDriverVersion,
        monitors: monitors.map(m => ({w: m.screenWidth, h: m.screenHeight, refreshRate: m.refreshRate})),
        compositor: window.windowUtils.layerManagerType, fission: Services.appinfo.fissionAutostart,
        cpuCount: sys("cpucount"), cpuName: sys("cpuname") || sys("cpuvendor"), memsize: sys("memsize"),
        devicePixelRatio: window.devicePixelRatio, extensions: addons});
})();
"""

PREFS_READBACK_JS = """
const out = {};
for (const name of arguments[0]) {
  const t = Services.prefs.getPrefType(name);
  out[name] = t == Services.prefs.PREF_BOOL ? Services.prefs.getBoolPref(name)
            : t == Services.prefs.PREF_INT ? Services.prefs.getIntPref(name)
            : t == Services.prefs.PREF_STRING ? Services.prefs.getStringPref(name) : null;
}
return out;
"""

OPEN_TABS_JS = """
const urls = arguments[0];
const principal = Services.scriptSecurityManager.getSystemPrincipal();
window.__ztOpenedAt = window.performance.now();
window.__ztOpenedTabs = urls.map(url => gBrowser.addTab(url, {triggeringPrincipal: principal, inBackground: true, skipAnimation: true}));
gBrowser.selectedTab = gBrowser.tabs[gBrowser.tabs.length - 1];
return gBrowser.tabs.length;
"""

WAIT_LOADED_JS = """
const [timeoutMs] = arguments; const done = arguments[arguments.length - 1];
const deadline = Date.now() + timeoutMs;
// Returns how many tabs are still loading, and the time from opening them until none was.
(function check() {
  const busy = gBrowser.tabs.filter(t => t.hasAttribute("busy"));
  if (!busy.length || Date.now() > deadline) {
    const opened = window.__ztOpenedAt;
    done({busy: busy.length, ms: opened === undefined || busy.length ? null : window.performance.now() - opened});
  } else setTimeout(check, 25);
})();
"""

SWITCH_JS = """
// Firefox's own tab-switch metric (browser.tabswitch.total) ends when the tab switcher fires
// "TabSwitched": the new tab's layers are ready. We also record the first paint after that.
const [index] = arguments; const done = arguments[arguments.length - 1];
const tab = gBrowser.tabs[index];
if (!tab || tab.selected) { done({skipped: true}); return; }
const pending = tab.hasAttribute("pending");
const now = () => window.performance.now();
let finished = false, switched = null;
const finish = (timeout) => { if (finished) return; finished = true;
  window.removeEventListener("TabSwitched", onSwitched, true);
  window.removeEventListener("MozAfterPaint", onPaint, true);
  done({ms: switched, painted_ms: timeout ? null : now() - t0, pending, timeout: !!timeout}); };
const onSwitched = () => { if (switched === null) switched = now() - t0; };
const onPaint = () => { if (switched !== null) finish(false); };
window.addEventListener("TabSwitched", onSwitched, true);
window.addEventListener("MozAfterPaint", onPaint, true);
const t0 = now();
gBrowser.selectedTab = tab;
setTimeout(() => finish(true), 15000);
"""

CLOSE_ALL_BUT_FIRST_JS = """
const keep = gBrowser.tabs[0];
gBrowser.selectedTab = keep;
for (const t of [...gBrowser.tabs]) if (t != keep) gBrowser.removeTab(t, {animate: false});
return gBrowser.tabs.length;
"""

NEW_FOREGROUND_TAB_JS = """
const {NavigableManager} = ChromeUtils.importESModule("chrome://remote/content/shared/NavigableManager.sys.mjs");
const handleOf = b => NavigableManager.getIdForBrowser(b);
const [url] = arguments; const done = arguments[arguments.length - 1];
const principal = Services.scriptSecurityManager.getSystemPrincipal();
const t0 = window.performance.now();
const tab = gBrowser.addTab(url, {triggeringPrincipal: principal, skipAnimation: true});
gBrowser.selectedTab = tab;
const browser = tab.linkedBrowser;
let firstStop = null;
const listener = {
  onStateChange(b, webProgress, request, flags) {
    if (b != browser || !webProgress.isTopLevel) return;
    const STOP = Ci.nsIWebProgressListener.STATE_STOP, WIN = Ci.nsIWebProgressListener.STATE_IS_WINDOW;
    if ((flags & STOP) && (flags & WIN) && b.currentURI.spec == url) {
      gBrowser.removeTabsProgressListener(listener);
      done({ms: window.performance.now() - t0, handle: handleOf(browser), remoteType: browser.remoteType});
    }
  }
};
gBrowser.addTabsProgressListener(listener);
setTimeout(() => { gBrowser.removeTabsProgressListener(listener); done({ms: null, timeout: true}); }, 30000);
"""

VISIBILITY_JS = """
return {chromeHidden: document.hidden, sizemode: window.windowState,
        contentActive: gBrowser.selectedBrowser.docShellIsActive,
        focused: Services.focus.activeWindow == window};
"""

SELECTED_HANDLE_JS = """const {NavigableManager} = ChromeUtils.importESModule("chrome://remote/content/shared/NavigableManager.sys.mjs");
const handleOf = b => NavigableManager.getIdForBrowser(b);
return handleOf(gBrowser.selectedBrowser);"""

NAV_TIMING_JS = """
const nav = performance.getEntriesByType("navigation")[0];
const fcp = performance.getEntriesByName("first-contentful-paint")[0];
return {ttfb: nav ? nav.responseStart : null, dcl: nav ? nav.domContentLoadedEventEnd : null,
        load: nav ? nav.loadEventEnd : null, fcp: fcp ? fcp.startTime : null};
"""


class Browser:
    def __init__(self, binary: Path, profile: Path, *, log: Path | None = None) -> None:
        self.binary = binary
        self.profile = profile
        self.port = free_port()
        self.log = log
        self.proc: subprocess.Popen | None = None
        self.m = Marionette(port=self.port)
        self.launch_wall: float | None = None
        self.ready_wall: float | None = None

    def start(self) -> None:
        user_js = self.profile / "user.js"
        text = user_js.read_text("utf-8") if user_js.exists() else ""
        lines = [ln for ln in text.splitlines() if '"marionette.port"' not in ln]
        lines.append(format_statement("marionette.port", self.port))
        user_js.write_text("\n".join(lines) + "\n", "utf-8")
        env = dict(os.environ, MOZ_REMOTE_ALLOW_SYSTEM_ACCESS="1", MOZ_NO_REMOTE="1",
                   MOZ_CRASHREPORTER_DISABLE="1")
        env.pop("MOZ_HEADLESS", None)
        out = open(self.log, "ab") if self.log else subprocess.DEVNULL
        self.launch_wall = time.time()
        self.proc = subprocess.Popen([str(self.binary), "-no-remote", "-profile", str(self.profile), "--marionette"],
                                     env=env, stdout=out, stderr=subprocess.STDOUT)
        self.m.connect(timeout=120)
        self.m.new_session()
        self.ready_wall = time.time()

    def chrome(self, script: str, *args, timeout_ms: int = 120_000):
        return self.m.execute(script, list(args), context="chrome", timeout_ms=timeout_ms)

    def chrome_async(self, script: str, *args, timeout_ms: int = 120_000):
        return self.m.execute_async(script, list(args), context="chrome", timeout_ms=timeout_ms)

    def content(self, script: str, *args, timeout_ms: int = 120_000):
        return self.m.execute(script, list(args), context="content", timeout_ms=timeout_ms)

    def procs(self) -> list[dict]:
        res = self.chrome_async(PROCINFO_JS)
        if isinstance(res, dict) and "error" in res:
            raise MarionetteError(res["error"])
        return res

    def focus_selected_tab(self) -> None:
        handle = self.chrome(SELECTED_HANDLE_JS)
        self.m.set_context("content")
        self.m.switch_to_window(handle)

    def quit(self) -> None:
        self.m.quit()
        if self.proc:
            try:
                self.proc.wait(60)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(30)


# ---- measurements --------------------------------------------------------------------------------------

_os_metrics = procstats.os_metrics_fn()


def process_site(p: dict) -> str | None:
    """The site a content process is locked to (Fission), e.g. "google.com" or "localhost"."""
    origin = p.get("origin") or ""
    if not origin or not p.get("type", "").startswith("web"):
        return None
    origin = origin.split("=", 1)[-1].split("^", 1)[0]
    return origin.split("://", 1)[-1].rstrip("/") or None


def memory_snapshot(b: Browser) -> dict:
    procs = b.procs()
    totals: dict[str, int] = {"gecko": 0}
    by_type: dict[str, dict[str, int]] = {}
    by_site: dict[str, dict[str, int]] = {}
    for p in procs:
        row = {"gecko": int(p.get("memory") or 0)}
        if _os_metrics:
            m = _os_metrics(p["pid"])
            if m:
                row.update(m)
        t = by_type.setdefault(p["type"], {"count": 0})
        t["count"] += 1
        site = process_site(p)
        s = by_site.setdefault(site, {"count": 0}) if site else None
        if s is not None:
            s["count"] += 1
        for k, v in row.items():
            totals[k] = totals.get(k, 0) + v
            t[k] = t.get(k, 0) + v
            if s is not None:
                s[k] = s.get(k, 0) + v
    return {"processes": len(procs), "total": totals, "by_type": by_type, "by_site": by_site}


def cpu_window(b: Browser, seconds: float) -> dict:
    """CPU used by all Zen processes over a window, as % of one core."""
    before = {p["pid"]: p for p in b.procs()}
    t0 = time.perf_counter()
    time.sleep(seconds)
    after = b.procs()
    wall = time.perf_counter() - t0
    total_ns = 0
    by_type: dict[str, float] = {}
    by_site: dict[str, float] = {}
    for p in after:
        prev = before.get(p["pid"])
        delta = int(p["cpu"]) - (int(prev["cpu"]) if prev else 0)
        delta = max(delta, 0)
        total_ns += delta
        by_type[p["type"]] = by_type.get(p["type"], 0) + delta
        site = process_site(p)
        if site:
            by_site[site] = by_site.get(site, 0) + delta
    exited = len(set(before) - {p["pid"] for p in after})
    to_pct = lambda ns: round(ns / (wall * 1e9) * 100, 3)
    return {"window_s": round(wall, 2), "cpu_pct": to_pct(total_ns),
            "by_type": {k: to_pct(v) for k, v in sorted(by_type.items())},
            "by_site": {k: to_pct(v) for k, v in sorted(by_site.items())}, "exited_processes": exited}


def tab_urls(server: WorkloadServer, start: int, count: int) -> list[str]:
    """Tab i goes to site i mod 10; every third tab is a live dashboard, the rest articles."""
    urls = []
    for i in range(start, start + count):
        kind = "app" if i % 3 == 2 else "article"
        urls.append(server.url(i, f"/{kind}/{i}"))
    return urls


def scenario_tabs(b: Browser, server: WorkloadServer, d: Durations, log) -> dict:
    out = {}
    opened = 0
    for target in d.tab_steps:
        urls = tab_urls(server, opened, target - opened)
        b.chrome(OPEN_TABS_JS, urls)
        opened = target
        loaded = b.chrome_async(WAIT_LOADED_JS, 120_000, timeout_ms=150_000)
        time.sleep(d.tab_settle)
        mem = memory_snapshot(b)
        cpu = cpu_window(b, d.tab_cpu_window)
        out[str(target)] = {"memory": mem, "cpu": cpu, "still_loading": loaded["busy"],
                            "load_all_ms": loaded["ms"]}
        log(f"    {target} tabs: {mem['total'].get('private_ws', mem['total']['gecko']) / 2**20:.0f} MiB, "
            f"cpu {cpu['cpu_pct']:.1f}%")
    return out


def scenario_switch(b: Browser, d: Durations, log) -> dict:
    """Two patterns: going back to the oldest background tab each time ("lru"), and
    flipping between the three most recently used tabs ("recent"), which is most switching."""
    count = b.chrome("return gBrowser.tabs.length;")
    half = max(d.switches // 2, 1)
    lru = (list(range(1, count)) * 3)[:half]
    recent_pool = lru[-3:] if len(lru) >= 3 else lru
    plan = [("lru", i) for i in lru] + [("recent", recent_pool[k % len(recent_pool)]) for k in range(half)]
    samples = []
    for kind, idx in plan:
        r = b.chrome_async(SWITCH_JS, idx, timeout_ms=20_000)
        if not r.get("skipped"):
            r["kind"] = kind
            samples.append(r)
        time.sleep(0.6)
    for kind in ("lru", "recent"):
        times = [s["ms"] for s in samples if s.get("ms") is not None and s["kind"] == kind]
        if times:
            log(f"    switch ({kind}) median {statistics.median(times):.1f} ms over {len(times)}")
    return {"samples": samples}


def scenario_close(b: Browser, d: Durations, log) -> dict:
    before = memory_snapshot(b)
    b.chrome(CLOSE_ALL_BUT_FIRST_JS)
    out = {"before": before}
    waited = 0.0
    for w in d.close_waits:
        time.sleep(w - waited)
        waited = w
        out[f"after_{int(w)}s"] = memory_snapshot(b)
    return out


def scenario_newtab(b: Browser, server: WorkloadServer, d: Durations, log) -> dict:
    """Open a foreground tab on a site with no open tabs: needs a fresh content process."""
    samples = []
    for i in range(d.new_tabs):
        url = server.url(i, f"/article/{500 + i}")
        r = b.chrome_async(NEW_FOREGROUND_TAB_JS, url, timeout_ms=40_000)
        if r.get("handle"):
            b.m.set_context("content")
            b.m.switch_to_window(r["handle"])
            r["timing"] = b.content(NAV_TIMING_JS)
        samples.append(r)
        b.chrome(CLOSE_ALL_BUT_FIRST_JS)
        time.sleep(3)
    times = [s["ms"] for s in samples if s.get("ms")]
    if times:
        log(f"    new tab median {statistics.median(times):.0f} ms")
    return {"samples": samples}


# A frame recorder for pages that don't have one (the workload's /scroll page has its own).
FRAME_RECORDER_JS = """
if (!window.__ztRecorder) {
  window.__ztRecorder = true; window.__frames = []; window.__rec = false;
  const f = ts => { if (window.__rec) window.__frames.push(ts); requestAnimationFrame(f); };
  requestAnimationFrame(f);
}
window.scrollTo(0, 0); window.__frames = []; window.__rec = true;
"""


def record_wheel_scroll(b: Browser, ticks: int, refresh: float | None, log, label: str = "scroll",
                        inject: bool = False) -> dict:
    """Scroll the selected tab with `ticks` wheel events and record every frame the page sees."""
    if inject:
        b.content(FRAME_RECORDER_JS)
    else:
        b.content("window.scrollTo(0, 0); window.__frames = []; window.__rec = true;")
    wheel = []
    for _ in range(ticks):
        wheel.append({"type": "scroll", "x": 400, "y": 300, "deltaX": 0, "deltaY": 120, "duration": 0,
                      "origin": "viewport"})
        wheel.append({"type": "pause", "duration": 70})
    before = {p["pid"]: p["cpu"] for p in b.procs()}
    t0 = time.perf_counter()
    b.m.perform_actions([{"type": "wheel", "id": "wheel", "actions": wheel}])
    time.sleep(1.0)
    frames = b.content("window.__rec = false; return [window.__frames, window.scrollY];")
    wall = time.perf_counter() - t0
    after = b.procs()
    cpu_ns = sum(max(int(p["cpu"]) - int(before.get(p["pid"], 0)), 0) for p in after)
    stamps, scroll_y = frames
    intervals = [b2 - a for a, b2 in zip(stamps, stamps[1:])]
    vsync = 1000 / refresh if refresh else None
    slow = sum(1 for x in intervals if vsync and x > 1.5 * vsync)
    res = {"frames": len(stamps), "intervals_ms": [round(x, 3) for x in intervals], "scrolled_px": scroll_y,
           "vsync_ms": vsync, "slow_frames": slow, "cpu_pct": round(cpu_ns / (wall * 1e9) * 100, 3)}
    if intervals:
        log(f"    {label}: {len(stamps)} frames, p95 {sorted(intervals)[int(len(intervals) * .95) - 1]:.1f} ms, "
            f"{slow} slow")
    return res


def scenario_scroll(b: Browser, server: WorkloadServer, d: Durations, log, refresh: float | None) -> dict:
    b.focus_selected_tab()
    b.m.navigate(server.url(0, "/scroll"))
    time.sleep(2)
    res = record_wheel_scroll(b, d.scroll_ticks, refresh, log)
    intervals = res["intervals_ms"]
    vsync = res["vsync_ms"]
    if vsync and intervals:
        # Frames should arrive at the monitor's refresh rate. If the median interval is off by more
        # than 5%, the display was off or the window wasn't being composited, and every rendering
        # number from this session is meaningless.
        typical = statistics.median(intervals)
        res["vsync_ok"] = abs(typical - vsync) <= 0.05 * vsync
        if not res["vsync_ok"]:
            log(f"    WARNING: frames every {typical:.2f} ms, but the monitor refreshes every {vsync:.2f} ms. "
                f"Is the display off? Rendering results from this session will be ignored.")
    return res


OPEN_BACKGROUND_TABS_JS = """
const urls = arguments[0];
const principal = Services.scriptSecurityManager.getSystemPrincipal();
for (const url of urls) gBrowser.addTab(url, {triggeringPrincipal: principal, inBackground: true, skipAnimation: true});
return gBrowser.tabs.length;
"""


def scenario_scrollstress(b: Browser, server: WorkloadServer, d: Durations, log, refresh: float | None) -> dict:
    """Scroll while the computer is busy: ten live dashboards in background tabs, and every CPU
    thread kept busy by other processes. Stands in for a slower or loaded machine."""
    b.focus_selected_tab()
    b.m.navigate(server.url(0, "/scroll"))
    b.chrome(OPEN_BACKGROUND_TABS_JS, [server.url(i, f"/app/{900 + i}") for i in range(10)])
    b.chrome_async(WAIT_LOADED_JS, 60_000, timeout_ms=90_000)
    burners = [subprocess.Popen([sys.executable, "-c", "while True: pass"])
               for _ in range(os.cpu_count() or 4)]
    try:
        time.sleep(3)
        res = record_wheel_scroll(b, d.scroll_ticks, refresh, log, label="scroll under load")
    finally:
        for proc in burners:
            proc.kill()
        for proc in burners:
            proc.wait(10)
    res["cpu_burners"] = len(burners)
    b.chrome(CLOSE_ALL_BUT_FIRST_JS)
    b.focus_selected_tab()
    return res


# Mouse-wheel notches as Gecko's widget layer receives them: 3 lines each, the Windows
# default. They go through the same handling as a real wheel (delta multipliers, the minimum
# line amount, Windows' system scroll speed override, smooth-scroll physics and APZ). Sending
# a native WM_MOUSEWHEEL instead was tried and isn't delivered on this Zen build.
WHEEL_NOTCHES_JS = """
const [notches, gapMs] = arguments; const done = arguments[arguments.length - 1];
const b = gBrowser.selectedBrowser;
const r = b.getBoundingClientRect();
let sent = 0;
const step = () => {
  window.windowUtils.sendWheelEvent(r.left + r.width / 2, r.top + r.height / 2, 0, 3, 0,
                                    1 /* DOM_DELTA_LINE */, 0, 0, 3, 0);
  if (++sent < notches) setTimeout(step, gapMs); else done(true);
};
step();
"""

FEEL_RECORDER_JS = """
window.scrollTo(0, 0);
window.__feel = []; window.__feelRec = true; window.__feelWheel = null;
if (!window.__feelInstalled) {
  window.__feelInstalled = true;
  addEventListener("wheel", e => { if (window.__feelRec && window.__feelWheel === null) window.__feelWheel = e.timeStamp; }, {passive: true});
  const f = ts => { if (window.__feelRec) window.__feel.push([ts, window.scrollY]); requestAnimationFrame(f); };
  requestAnimationFrame(f);
}
"""


def _feel_profile(samples: list, wheel_ts: float | None) -> dict:
    if not samples:
        return {}
    start_y = samples[0][1]
    final_y = samples[-1][1]
    dist = final_y - start_y
    t0 = wheel_ts if wheel_ts is not None else samples[0][0]
    t90 = next((t - t0 for t, y in samples if dist and (y - start_y) >= 0.9 * dist), None)
    settle = next((t - t0 for t, y in samples if y == final_y), None)
    return {"px": dist, "t90_ms": t90, "settle_ms": settle}


def scenario_scrollfeel(b: Browser, server: WorkloadServer, d: Durations, log) -> dict:
    """Describe the scroll motion: how far one wheel notch goes and how long it takes to stop,
    and the same for five quick notches. Paint skipping is turned off for the measurement so
    the page sees the scroll position of every frame instead of every few frames."""
    b.focus_selected_tab()
    b.m.navigate(server.url(0, "/scroll"))
    time.sleep(1.5)
    b.chrome('Services.prefs.setBoolPref("apz.paint_skipping.enabled", false);')
    notch, flick = [], []
    try:
        for kind, notches, gap in (("notch", 1, 0), ("notch", 1, 0), ("notch", 1, 0), ("flick", 5, 40)):
            b.content(FEEL_RECORDER_JS)
            time.sleep(0.3)
            b.chrome_async(WHEEL_NOTCHES_JS, notches, gap, timeout_ms=10_000)
            time.sleep(1.5)
            samples, wheel_ts = b.content("window.__feelRec = false; return [window.__feel, window.__feelWheel];")
            prof = _feel_profile(samples, wheel_ts)
            (notch if kind == "notch" else flick).append(prof)
    finally:
        b.chrome('Services.prefs.clearUserPref("apz.paint_skipping.enabled");')
    med = lambda rows, k: statistics.median([r[k] for r in rows if r.get(k) is not None]) if any(
        r.get(k) is not None for r in rows) else None
    res = {"notches": notch, "flicks": flick,
           "notch_px": med(notch, "px"), "notch_t90_ms": med(notch, "t90_ms"),
           "notch_settle_ms": med(notch, "settle_ms"),
           "flick_px": med(flick, "px"), "flick_settle_ms": med(flick, "settle_ms")}
    log(f"    scroll feel: one notch {res['notch_px']} px, stops after {res['notch_settle_ms']} ms; "
        f"five notches {res['flick_px']} px")
    return res


def scenario_realweb(b: Browser, server: WorkloadServer, d: Durations, log, refresh: float | None,
                     sites: str = "news") -> dict:
    """Open the real sites at once in background tabs, then measure loading, network use,
    memory and CPU, and scrolling on the first one."""
    urls = realweb.site_urls(sites, server)
    site_of = b.chrome(realweb.SITES_OF_JS, urls)
    b.chrome(realweb.NET_START_JS)
    t0 = time.perf_counter()
    b.chrome(OPEN_TABS_JS, urls)
    loaded = b.chrome_async(WAIT_LOADED_JS, 60_000, timeout_ms=90_000)
    time.sleep(d.tab_settle)
    mem = memory_snapshot(b)
    cpu = cpu_window(b, d.tab_cpu_window)
    net = b.chrome(realweb.NET_STOP_JS)
    net["window_s"] = round(time.perf_counter() - t0, 1)
    # Scroll the first real site (a long news front page, or an article).
    b.chrome("gBrowser.selectedTab = window.__ztOpenedTabs[0];")
    time.sleep(3)
    b.focus_selected_tab()
    try:
        scroll = record_wheel_scroll(b, d.scroll_ticks, refresh, log, label="real-site scroll", inject=True)
    except Exception as exc:
        scroll = {"error": repr(exc)}
    log(f"    real sites: {mem['total'].get('private_ws', mem['total']['gecko']) / 2**20:.0f} MiB, "
        f"cpu {cpu['cpu_pct']:.1f}%, {net['requests']} requests, {net['bytes'] / 1e6:.1f} MB, "
        f"{loaded['busy']} still loading")
    for t in [t for t in net.get("tabs", []) if t.get("opened")]:
        log(f"      {t['url'][:70]}  ({t['title'][:40]}): {t['requests']} requests, {t['bytes'] / 1e6:.1f} MB")
    other = net.get("other") or {}
    srcs = sorted((other.get("by_source") or {}).items(), key=lambda kv: -kv[1]["requests"])[:6]
    log(f"      outside tabs: {other.get('requests', 0)} requests, {other.get('bytes', 0) / 1e6:.1f} MB; by source "
        + ", ".join(f"{k} {v['requests']}" for k, v in srcs)
        + "; top hosts " + ", ".join(f"{h} {n}" for h, n in (other.get("top_hosts") or [])[:6]))
    b.chrome(CLOSE_ALL_BUT_FIRST_JS)
    return {"memory": mem, "cpu": cpu, "net": net, "load_all_ms": loaded["ms"],
            "still_loading": loaded["busy"], "scroll": scroll, "sites": urls, "site_of": site_of,
            "site_set": sites, "realweb_version": realweb.SITE_SETS[sites][0]}


def scenario_video(b: Browser, server: WorkloadServer, d: Durations, log) -> dict:
    if not server.clip_path:
        return {"skipped": "no video clip"}
    b.focus_selected_tab()
    b.m.navigate(server.url(1, "/video"))
    started = b.m.execute_async("""const done = arguments[arguments.length-1]; const v = document.getElementById('v');
      v.play().then(() => done(true), e => done(String(e)));""", context="content", timeout_ms=30_000)
    if started is not True:
        return {"skipped": f"play() failed: {started}"}
    time.sleep(3)
    q0 = b.content("const q = document.getElementById('v').getVideoPlaybackQuality(); return [q.totalVideoFrames, q.droppedVideoFrames];")
    cpu = cpu_window(b, d.video_window)
    q1 = b.content("const q = document.getElementById('v').getVideoPlaybackQuality(); return [q.totalVideoFrames, q.droppedVideoFrames];")
    mem = memory_snapshot(b)
    info = b.content("const v = document.getElementById('v'); return {w: v.videoWidth, h: v.videoHeight, src: v.currentSrc};")
    log(f"    video: cpu {cpu['cpu_pct']:.1f}%, dropped {q1[1] - q0[1]} of {q1[0] - q0[0]}")
    b.m.navigate(server.url(0, "/blank"))
    return {"cpu": cpu, "frames": q1[0] - q0[0], "dropped": q1[1] - q0[1], "memory": mem, "video": info}


# ---- profiles and sessions --------------------------------------------------------------------------------

def write_user_js(profile: Path, prefs: dict[str, PrefValue]) -> None:
    lines = ["// ZenTune benchmark profile. Throwaway; safe to delete."]
    lines += [format_statement(k, v) for k, v in BENCH_PREFS.items()]
    if prefs:
        lines.append("// configuration under test")
        lines += [format_statement(k, v) for k, v in prefs.items()]
    (profile / "user.js").write_text("\n".join(lines) + "\n", "utf-8")


def extension_id(xpi: str) -> str:
    """The add-on ID from an extension's manifest."""
    with zipfile.ZipFile(xpi) as z:
        manifest = json.loads(z.read("manifest.json"))
    bss = manifest.get("browser_specific_settings") or manifest.get("applications") or {}
    return bss.get("gecko", {}).get("id") or ""


ACTIVE_ADDONS_JS = """
const done = arguments[arguments.length - 1];
const {AddonManager} = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
AddonManager.getAllAddons().then(all => done(all
  .filter(a => a.type == "extension" && !a.isSystem && !a.isBuiltin)
  .map(a => ({id: a.id, name: a.name, version: a.version, active: a.isActive,
               userDisabled: a.userDisabled, appDisabled: a.appDisabled, signedState: a.signedState}))));
"""


def make_template(binary: Path, workdir: Path, server: WorkloadServer, log,
                  extensions: tuple[str, ...] = (), realweb_sites: str | None = None, name: str = "template") -> Path:
    """A profile that has already done its first-run work (caches, extensions, remote
    settings), so sessions measure normal starts rather than profile creation. Extensions are
    installed here, so their own first-run work (uBlock Origin compiling its filter lists)
    is done before anything is measured."""
    tpl = workdir / name
    if tpl.exists():
        shutil.rmtree(tpl)
    tpl.mkdir(parents=True)
    write_user_js(tpl, {})
    # Extensions get much longer: uBlock Origin downloads and compiles its filter lists after
    # install and only saves the compiled copy ("selfie") about a minute after that. With a short
    # warm-up every session repeated that work, which cost 3-4% of a core for two minutes.
    for i, wait in enumerate((300, 120) if extensions else (45, 15)):
        log(f"  warming {name} profile ({i + 1}/2, {wait}s)")
        b = Browser(binary, tpl, log=workdir / "zen-template.log")
        b.start()
        if i == 0:
            for xpi in extensions:
                b.m.set_context("chrome")
                log(f"    installed {b.m.install_addon(str(Path(xpi).resolve()))}")
            # Visit each workload page type once so first-visit work happens here.
            b.focus_selected_tab()
            for url in (server.url(0, "/article/1"), server.url(1, "/app/2"), server.url(2, "/scroll")):
                b.m.navigate(url)
            if realweb_sites:
                b.m.send("WebDriver:SetTimeouts", {"pageLoad": 45_000})
                for url in realweb.site_urls(realweb_sites, server):
                    realweb.accept_consent(b, url, log)
                b.m.navigate(server.url(0, "/blank"))
        time.sleep(wait)
        if extensions and i == 1:
            # Show that the extensions have finished their first-run work.
            cpu = cpu_window(b, 20)
            ext = sum(v["cpu_pct"] if isinstance(v, dict) else v for k, v in cpu["by_type"].items() if k == "extension")
            log(f"    extension process CPU at the end of warm-up: {ext:.2f}% of a core")
        b.quit()
    for name in ("sessionstore.jsonlz4", "sessionstore-backups"):
        p = tpl / name
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists():
            p.unlink()
    return tpl


@dataclass
class Config:
    name: str
    prefs: dict[str, PrefValue] = field(default_factory=dict)
    extensions: list[str] = field(default_factory=list)   # paths to signed .xpi files
    # Trust (switch the content blocker off for) the real sites under test. uBlock Origin only.
    trust_sites: bool = False


def set_ublock_trusted(b: Browser, hosts: list[str]) -> list[str]:
    """Replace uBlock Origin's trusted sites with these hosts, through its own settings page."""
    url = b.chrome(f'return WebExtensionPolicy.getByID("{realweb.UBLOCK_ORIGIN}").getURL("whitelist.html");')
    b.focus_selected_tab()
    b.m.navigate(url)
    res = b.m.execute_async(realweb.UBO_SET_TRUSTED_JS, ["\n".join(hosts)], context="content", timeout_ms=30_000)
    if not isinstance(res, dict) or "error" in res:
        raise RuntimeError(f"could not set uBlock Origin's trusted sites: {res}")
    missing = set(hosts) - set(res["whitelist"])
    if missing:
        raise RuntimeError(f"uBlock Origin did not keep these trusted sites: {sorted(missing)}")
    b.m.navigate("about:blank")
    return res["whitelist"]


def run_session(binary: Path, template: Path, workdir: Path, config: Config, run_index: int,
                server: WorkloadServer, d: Durations, scenarios: tuple[str, ...], log,
                keep_profile: bool = False, sites: str = "news") -> dict:
    prof = Path(tempfile.mkdtemp(prefix=f"s-{config.name}-{run_index}-", dir=workdir))
    shutil.rmtree(prof)
    shutil.copytree(template, prof)
    write_user_js(prof, config.prefs)
    result: dict = {"config": config.name, "prefs": config.prefs, "run": run_index,
                    "started": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        startups = []
        # The first start of a copied profile is not a normal start: Zen notices the profile has
        # moved and re-registers its extensions, which can leave an extension inactive or redoing
        # its first-run work. So every session starts and quits at least once before measuring.
        repeats = max(d.startup_repeats if "startup" in scenarios else 0, 1)
        for k in range(repeats + 1):
            b = Browser(binary, prof, log=workdir / "zen.log")
            b.start()
            s = b.chrome(STARTUP_JS)
            startups.append({
                "first_paint_ms": (s["firstPaint"] - s["process"]) if s["firstPaint"] and s["process"] else None,
                "session_restored_ms": (s["sessionRestored"] - s["process"]) if s["sessionRestored"] and s["process"] else None,
                "launch_to_ready_ms": round((b.ready_wall - b.launch_wall) * 1000),
            })
            if k < repeats:
                # Longer after the first start of a profile with extensions, so Zen finishes
                # re-registering them before it quits.
                time.sleep(15 if (k == 0 and config.extensions) else 5)
                b.quit()
                time.sleep(2)
        result["startup"] = startups
        log(f"    startup: first paint {[x['first_paint_ms'] for x in startups]} ms")

        if run_index == 0:
            result["env"] = b.chrome_async(ENV_JS)
        refresh = None
        env = result.get("env") or b.chrome_async(ENV_JS)
        if env.get("monitors"):
            refresh = env["monitors"][0].get("refreshRate") or None
        result["refresh_rate"] = refresh
        result["prefs_effective"] = b.chrome(PREFS_READBACK_JS, list(config.prefs))
        mismatched = {k: v for k, v in result["prefs_effective"].items() if v != config.prefs[k]}
        if mismatched:
            raise RuntimeError(f"prefs did not take effect: {mismatched}")
        wanted = {extension_id(x) for x in config.extensions}
        result["extension_restarts"] = 0
        for attempt in range(3):
            for _ in range(20):  # extensions can still be starting just after the window appears
                result["extensions"] = b.chrome_async(ACTIVE_ADDONS_JS)
                active = {a["id"] for a in result["extensions"] if a["active"]}
                if active == wanted:
                    break
                time.sleep(0.5)
            if active == wanted or attempt == 2:
                break
            # Now and then Zen leaves an installed, enabled extension unstarted after a profile
            # copy. A restart starts it; the session counts only if it then runs as configured.
            log(f"    extensions not running yet ({sorted(wanted - active)}); restarting Zen")
            result["extension_restarts"] += 1
            b.quit()
            time.sleep(3)
            b = Browser(binary, prof, log=workdir / "zen.log")
            b.start()
        if wanted - active or active - wanted:
            raise RuntimeError(f"extensions not as configured: wanted {sorted(wanted)}, active {sorted(active)}, "
                               f"installed {result['extensions']}")
        if config.trust_sites:
            result["trusted_sites"] = set_ublock_trusted(b, realweb.trusted_hosts(realweb.site_urls(sites, server)))
        b.m.set_window_rect(1280, 860)
        b.chrome("window.focus();")
        result["visibility_start"] = b.chrome(VISIBILITY_JS)

        time.sleep(d.settle_after_start)
        if "idle" in scenarios:
            result["idle"] = {"memory": memory_snapshot(b), "cpu": cpu_window(b, d.idle_window)}
            log(f"    idle: cpu {result['idle']['cpu']['cpu_pct']:.2f}%")
        if "tabs" in scenarios or "switch" in scenarios or "close" in scenarios:
            result["tabs"] = scenario_tabs(b, server, d, log)
        if "switch" in scenarios:
            result["switch"] = scenario_switch(b, d, log)
        if "close" in scenarios:
            result["close"] = scenario_close(b, d, log)
        if "newtab" in scenarios:
            result["newtab"] = scenario_newtab(b, server, d, log)
        if "scroll" in scenarios:
            result["scroll"] = scenario_scroll(b, server, d, log, refresh)
        if "scrollfeel" in scenarios:
            result["scrollfeel"] = scenario_scrollfeel(b, server, d, log)
        if "scrollstress" in scenarios:
            result["scrollstress"] = scenario_scrollstress(b, server, d, log, refresh)
        if "video" in scenarios:
            result["video"] = scenario_video(b, server, d, log)
        if "realweb" in scenarios:
            result["realweb"] = scenario_realweb(b, server, d, log, refresh, sites)
        result["visibility_end"] = b.chrome(VISIBILITY_JS)
        b.quit()
    finally:
        if not keep_profile:
            shutil.rmtree(prof, ignore_errors=True)
    result["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return result


def record_media(binary: Path, template: Path, workdir: Path, server: WorkloadServer, log, seconds: int = 20) -> dict:
    """Record a test clip in the browser itself (no ffmpeg needed)."""
    prof = workdir / "media-profile"
    if prof.exists():
        shutil.rmtree(prof)
    shutil.copytree(template, prof)
    b = Browser(binary, prof, log=workdir / "zen-media.log")
    b.start()
    try:
        b.focus_selected_tab()
        b.m.navigate(server.url(0, "/make-media"))
        res = b.m.execute_async(f"window.recordClip({seconds}).then(arguments[arguments.length-1], e => arguments[arguments.length-1](String(e)));",
                                context="content", timeout_ms=(seconds + 60) * 1000)
        log(f"  recorded test clip: {res}")
        return res
    finally:
        b.quit()
        shutil.rmtree(prof, ignore_errors=True)


def host_info() -> dict:
    info = {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine()}
    try:
        if sys.platform.startswith("win"):
            ps = ("$c=Get-CimInstance Win32_Processor; $m=Get-CimInstance Win32_ComputerSystem; "
                  "$g=Get-CimInstance Win32_VideoController; $p=(Get-CimInstance Win32_PowerPlan -Namespace root\\cimv2\\power "
                  "-Filter 'IsActive=True' -ErrorAction SilentlyContinue).ElementName; "
                  "@{cpu=$c[0].Name; cores=$c[0].NumberOfCores; threads=$c[0].NumberOfLogicalProcessors; "
                  "ram_gb=[math]::Round($m.TotalPhysicalMemory/1GB,1); gpus=@($g|%{$_.Name}); power_plan=$p}|ConvertTo-Json -Compress")
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
            info.update(json.loads(out.stdout))
        elif sys.platform == "darwin":
            q = lambda k: subprocess.run(["sysctl", "-n", k], capture_output=True, text=True).stdout.strip()
            info.update(cpu=q("machdep.cpu.brand_string"), ram_gb=round(int(q("hw.memsize")) / 2**30, 1))
        else:
            cpu = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "")
            mem = next((int(l.split()[1]) for l in open("/proc/meminfo") if l.startswith("MemTotal")), 0)
            info.update(cpu=cpu, ram_gb=round(mem / 2**20, 1))
    except Exception as exc:  # host details are nice to have, never fatal
        info["host_info_error"] = str(exc)
    return info


class KeepAwake:
    """Stop the computer (and display) from sleeping while a benchmark runs: a sleeping
    display stops vsync, which would wreck the rendering numbers."""

    def __enter__(self) -> "KeepAwake":
        self._proc = None
        if sys.platform.startswith("win"):
            import ctypes
            # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED keeps the display on, but
            # doesn't turn it back on once Windows has switched it off for being idle. Input does:
            # a mouse "move" of zero pixels wakes it without moving the pointer.
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
            ctypes.windll.user32.mouse_event(0x0001, 0, 0, 0, 0)  # MOUSEEVENTF_MOVE
        elif sys.platform == "darwin" and shutil.which("caffeinate"):
            self._proc = subprocess.Popen(["caffeinate", "-dis", "-w", str(os.getpid())])
        return self

    def __exit__(self, *exc) -> None:
        if sys.platform.startswith("win"):
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        if self._proc:
            self._proc.terminate()


def run_benchmark(binary: Path, configs: list[Config], runs: int, out_dir: Path, d: Durations,
                  scenarios: tuple[str, ...], video: Path | None, log, keep_profiles: bool = False,
                  sites: str = "news") -> Path:
    with KeepAwake():
        return _run_benchmark(binary, configs, runs, out_dir, d, scenarios, video, log, keep_profiles, sites)


def _run_benchmark(binary: Path, configs: list[Config], runs: int, out_dir: Path, d: Durations,
                   scenarios: tuple[str, ...], video: Path | None, log, keep_profiles: bool = False,
                   sites: str = "news") -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    workdir = Path(tempfile.mkdtemp(prefix="zentune-bench-"))
    app = read_application_ini(binary)
    meta = {
        "zentune_version": __version__, "workload_version": WORKLOAD_VERSION,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "zen": {"binary": str(binary), "version": app.get("Version"), "build_id": app.get("BuildID")},
        "host": host_info(), "runs": runs,
        # Extension file names only: a full path would put the local user name in shared results.
        "configs": [{**c.__dict__, "extensions": [Path(x).name for x in c.extensions]} for c in configs],
        "extension_ids": {Path(x).name: extension_id(x) for c in configs for x in c.extensions},
        "scenarios": list(scenarios), "durations": d.__dict__, "bench_prefs": BENCH_PREFS,
        "realweb_sites": sites if "realweb" in scenarios else None,
        "os_memory_metrics": procstats.os_memory_labels(),
    }
    (out_dir / "run.json").write_text(json.dumps(meta, indent=2) + "\n", "utf-8")
    log(f"Zen {app.get('Version')} ({app.get('BuildID')}); results in {out_dir}")
    try:
        with WorkloadServer(workdir / "media", video) as server:
            # One template per set of extensions, so each configuration starts from a profile
            # that has done its first-run work with exactly its own extensions.
            templates: dict[tuple[str, ...], Path] = {}
            for c in configs:
                key = tuple(sorted(c.extensions))
                if key not in templates:
                    templates[key] = make_template(binary, workdir, server, log, key,
                                                   sites if "realweb" in scenarios else None,
                                                   name=f"template-{len(templates)}")
            template = templates[()] if () in templates else next(iter(templates.values()))
            if "video" in scenarios and not server.clip_path:
                try:
                    record_media(binary, template, workdir, server, log)
                except Exception as exc:
                    log(f"  could not record a test clip ({exc}); the video scenario will be skipped")
            for r in range(runs):
                # Rotate the order each round so no configuration always goes first.
                order = configs[r % len(configs):] + configs[: r % len(configs)]
                for c in order:
                    log(f"  run {r + 1}/{runs}: {c.name}")
                    t0 = time.time()
                    try:
                        res = run_session(binary, templates[tuple(sorted(c.extensions))], workdir, c, r, server, d,
                                          scenarios, log, keep_profiles, sites)
                    except Exception as exc:
                        log(f"    FAILED: {exc!r}")
                        res = {"config": c.name, "run": r, "error": repr(exc)}
                    res["duration_s"] = round(time.time() - t0)
                    (out_dir / f"{c.name}-{r + 1:02d}.json").write_text(json.dumps(res, indent=1) + "\n", "utf-8")
    finally:
        if not keep_profiles:
            shutil.rmtree(workdir, ignore_errors=True)
    return out_dir
