# Benchmark methodology

ZenTune only ships a pref if it makes a repeatable, measured difference on a defined
workload. This folder holds the method and the raw results. The harness is part of the
tool (`zentune bench`), so anyone can rerun it on their own machine.

## What a run looks like

```
zentune bench run --length medium --runs 5 --configs baseline,balanced,lightweight,performance
zentune bench report benchmarks/results/<folder>
```

- **Configurations.** `baseline` is Zen with no ZenTune prefs. Each other configuration is a
  preset, or a name followed by items: `name:pref=value,@preset,@scroll-feel,+extension.xpi`.
  Separate configurations with `;` when one has several items. `--extension file.xpi` installs
  an extension in every configuration, baseline included. Each configuration is compared only
  with the baseline measured in the same run, on the same machine, Zen build and workload, or
  with another configuration of the same run given by `--reference`.
- **Sessions.** Each session copies a warmed-up template profile, adds the configuration's
  prefs, starts Zen, runs every scenario, and quits. The template has already done its
  first-run work (caches, built-in extensions, remote settings), so sessions measure normal
  starts rather than profile creation.
- **Interleaving.** Sessions run in rotating order (A B C, B C A, C A B, ...), so slow drift on
  the machine (thermals, background updates, Windows indexing) spreads across all
  configurations instead of landing on whichever ran first.
- **Repeats.** Five sessions per configuration by default. A result counts only when the
  exact two-sided Mann-Whitney U test gives p < 0.05 **and** the medians differ by more than
  the metric's noise floor (5% for timings, 2% for memory, 10% for CPU). With 5 runs against
  5, the smallest possible p is 0.008, so the test can detect a clean separation but not a
  marginal one. Results are reported as medians with the interquartile range.
- **Verification.** Before measuring, each session reads the configuration's prefs back from
  the running browser and stops if any did not take effect. It also records whether the
  window was visible and focused, since a hidden window stops painting and would invalidate
  the rendering numbers.

## The workload

Everything is served offline by the harness from 127.0.0.1, generated from fixed seeds, so
every run gets byte-identical pages (workload version 1):

| Page | Stands in for | Content |
|---|---|---|
| `/article/<n>` | News sites, blogs, docs | ~140 paragraphs, ~20 images (800x480 and 1200x700), a ~300 KB script bundle that builds app state, a 2 s timer and a scroll handler |
| `/app/<n>` | Dashboards, chat, mail | A 1,000-row table updated twice a second, a canvas chart drawn every frame, a 100 ms polling timer, a CSS animation |
| `/scroll` | Long mixed pages | 60 sections of text, images and card grids, plus a frame recorder |
| `/video` | Video playback | A 720p VP8 clip recorded in the browser at the start of the run (no ffmpeg needed), or your own file via `--video` |

Real browsing spreads tabs over many sites, and Zen gives each site its own content
processes, so pages are spread over ten hostnames (`zentune-site1.test` ...
`zentune-site10.test`). Each is a separate *site*: a shared parent domain like
`a.zentune.test` / `b.zentune.test` would put them in the same process. The benchmark
profile resolves them to 127.0.0.1 with `network.dns.localDomains`. Every third tab is a
dashboard; the rest are articles.

## Scenarios

| Scenario | What happens | Metrics |
|---|---|---|
| startup | Start Zen 3 times on the session profile | Time to first paint and to session restored, from `Services.startup.getStartupInfo()`. Warm starts only (the first start of each session is dropped) |
| idle | One blank tab, 30 s settle, then 30 s window | CPU of all Zen processes; memory |
| tabs | Open 10 background tabs at once (ctrl-click style), one per site, then 20 more over the same sites; wait for loads, settle 20 s, then 20 s window | Time from opening a batch until every tab has loaded (a burst of new sites, which shows the cost of fewer spare processes); memory, process count, CPU with one foreground tab and the rest in the background |
| switch | 10 switches to the oldest background tab, then 10 between the 3 most recent tabs | Time until the tab switcher reports the new tab's layers ready (`TabSwitched`, the endpoint of Firefox's own `browser.tabswitch.total` metric), and until the next paint |
| close | Close all but one tab | Memory 5 s and 30 s later |
| newtab | 6 times, 3 s apart: open a foreground tab on a site with no open tabs | Time until the page finishes loading. It needs a content process, but the 3 s gap lets Zen replace a used spare, so this measures one new site at a time; the tabs scenario covers bursts |
| scroll | 40 mouse-wheel ticks (real wheel events through the compositor) on the long page | Frame intervals from `requestAnimationFrame`: 95th percentile and share of frames slower than 1.5x vsync; CPU |
| video | Play the clip for 20 s | CPU by process type (parent, GPU, decoder), dropped frames, memory |

Three more scenarios run only when asked for with `--scenarios`:

| Scenario | What happens | Metrics |
|---|---|---|
| scrollfeel | On the long page: one wheel notch, three times, then five notches 40 ms apart. Each notch is 3 lines, the Windows default, sent as a widget-level wheel event, so Zen's wheel prefs, Windows' scroll-speed override, smooth-scroll physics and APZ all apply as for a real mouse. Paint skipping is turned off while measuring, so the page sees every frame's scroll position | Distance of one notch and of five; time until one notch reaches 90% of its distance, and until it stops. These describe the motion and get no better/worse verdict |
| scrollstress | Ten live dashboards in background tabs, and every CPU thread kept busy by other processes, then the scroll scenario again | Same as scroll, under load: a stand-in for a slower or busier machine |
| realweb | **Online.** Opens a set of live sites at once in background tabs, waits up to 60 s for them to load, settles 20 s, then measures for 20 s; finally scrolls the first site. `--sites news` (the default) is 8 ad-heavy news front pages; `--sites everyday` is Wikipedia, Google, YouTube, Perplexity, Copilot, ChatGPT and a page on localhost (the lists are in `src/zentune/bench/realweb.py`) | Time until all loaded, requests and bytes downloaded (counted in the parent process), memory, CPU, scrolling frame times; and per site, the memory and CPU of the processes Fission gave it and the requests its tab and service worker made |

`--length quick` shortens everything to check that the harness works; `--length full` uses
longer windows and adds 5- and 20-tab steps.

## Extensions and real sites

Extensions are installed into the configuration's template profile through Marionette, and
the template then runs for 7 minutes, so first-run work happens before anything is measured.
uBlock Origin, for one, compiles its filter lists and saves the result about a minute after
install; a profile copied before that repeats the work in every session. The log records the
extension process's CPU at the end of the warm-up. Every session checks that exactly the configured
extensions are active, and stops if not. Extension updates are off during runs.

To repeat the uBlock Origin runs, download it from
<https://addons.mozilla.org/firefox/addon/ublock-origin/> (Download file, or right-click "Add to
Firefox" and save the link), then:

```
zentune bench run --length medium --runs 5 --reference ubo \
    --scenarios startup,idle,tabs,switch,close,newtab,scroll,video,realweb \
    --configs "baseline;ubo:+ublock_origin-1.76.0.xpi;lightweight-ubo:@lightweight,+ublock_origin-1.76.0.xpi"
```

To see whether switching uBlock Origin off for sites with few ads helps, add `trust-sites` to a
configuration. Each session then sets uBlock Origin's trusted sites to the hosts of the sites
under test, through its own settings page, and reads the list back before measuring:

```
zentune bench run --length medium --runs 5 --scenarios realweb --sites everyday --reference ubo     --configs "baseline;ubo:+ublock_origin-1.76.0.xpi;ubo-trusted:+ublock_origin-1.76.0.xpi,trust-sites"
```

The realweb scenario needs care in reading:
- **Live pages change.** Ads are auctioned per view and front pages change through the day,
  so real-site numbers spread more than offline ones. Configurations are interleaved, so this
  spreads evenly.
- **Returning visitor.** The template visits each site once and clicks its cookie banner's
  "accept" button (matched by common wording), so sessions see the sites with ads loaded, as
  someone who has used them before would. The log shows which banners were found.
- **Ad networks may hold back from automation.** The browser reports `navigator.webdriver`,
  and ad networks screen out bot traffic. If anything, the baseline sees fewer ads than a
  person would, so a content blocker's measured savings are on the low side.
- **The template's cache.** Sessions start with the template's HTTP cache, so bytes
  downloaded are what a returning visitor fetches, not a first visit.
- **Signed out, and not every site.** Signed-in pages (a ChatGPT conversation, your YouTube
  feed) are heavier and can't be tested without an account. Two sites refuse automated
  browsers, so they aren't in the everyday set: Google search results (a robot check) and
  claude.ai (a Cloudflare challenge).
- **A fresh start first.** Each session starts Zen once and quits before the measured start.
  The first start of a copied profile re-registers its extensions, which left uBlock Origin
  sometimes inactive and sometimes redoing its first-run work (1,500 extra requests).
- **The first two real-site runs scrolled the wrong tab.** Zen inserts each background tab
  next to the current one, so the "first" tab was the last site opened: weather.com in
  2026-11-13-ublock, and chatgpt.com in 2026-11-13-everyday. Since fixed.

## How memory is counted

Zen is a dozen or more processes, so "memory use" depends on what you count. The harness
records, for every process, both the OS's numbers and Gecko's own figure, and reports totals:

- **Windows:**
  - **private working set** is Task Manager's default "Memory" column: pages in RAM that belong
    to that process alone. ZenTune uses it as the headline number.
  - **working set** also counts shared pages (DLLs, shared memory) once in every process, so its
    total overstates.
  - **private bytes** (commit) is everything the process has committed, including paged-out
    memory. Gecko's `requestProcInfo()` figure is the same number on Windows.
- **Linux:**
  - **PSS** splits shared pages between the processes sharing them, so its total is the fairest
    sum.
  - **USS** is private pages only, and **RSS** double-counts shared pages.
- **macOS:** only Gecko's own per-process figure is recorded.

CPU is the processes' total CPU time over the window, as a percentage of one core (100% =
one core fully busy).

## Things the harness controls, and why

The benchmark profile sets a few prefs for every configuration, baseline included (listed
in each results folder's `run.json`):

- `remote.prefs.recommended = false`. Gecko's automation layer (Marionette) normally applies
  about 100 "recommended" test prefs. Among them, it turns **off** tab unloading, process
  priority management, background thread priority and window occlusion tracking. Every
  CPU and memory number would be wrong without this.
- `widget.windows.window_occlusion_tracking.enabled = false`. Windows stops painting a window
  it thinks is covered. The benchmark window stands in for the one you are looking at, so it
  must never count as covered.
- `app.update.disabledForTesting = true`, so no update downloads mid-run. The welcome screen,
  default-browser prompt and crash-restore prompts are turned off.
- Automation itself costs a little: `navigator.webdriver` is true, and each measurement is a
  short script call. Both affect every configuration equally.

The harness keeps the PC and display awake while it runs, since a display that is off stops
real vsync. Windows doesn't turn a display back on just because a program asks it to stay on,
so the harness also sends a zero-pixel mouse move at the start, which wakes it without moving
the pointer.

As a check, every session compares the frame interval during scrolling with the monitor's
refresh rate. If the median is off by more than 5%, the display was off or the window wasn't
being composited. That session's scrolling and paint timings are then left out of the report,
and the report says how many sessions this hit. (The first attempt at the preset comparison on
2026-11-13 ran with the display switched off by Windows. It was thrown away and rerun, and is
why this check exists.)

## Limits

- **Two machines differ more than two presets do.** Compare results only within one run.
- **Synthetic pages are not YouTube or Google Docs.** The offline workload is for
  repeatability; [docs/manual-testing.md](../docs/manual-testing.md) covers real sites.
- **Memory-pressure behaviour is not exercised.** Tab unloading only starts when the OS
  reports low memory, and a benchmark that fills RAM on purpose would measure the OS's paging
  more than Zen.
- **Back and Forward are not exercised,** so back-forward cache prefs cannot be evaluated here.
- **Frame timing is measured on the content main thread.** The compositor can still scroll
  smoothly while the main thread is late, so the scroll numbers are conservative. The scroll
  scenarios keep the scrolled page itself light, so its main thread is free to report each
  frame.
- **No GPU utilisation counter.** The GPU process's CPU time is recorded, but not the GPU's own
  load.

## Results

Each folder in [results/](results/) holds `run.json` (machine, Zen build, configurations,
durations), one JSON file per session with every raw sample, and `report.md`.

| Run | What it compared |
|---|---|
| [2026-11-13-ablation](results/2026-11-13-ablation/report.md) | Five candidate prefs, one at a time, against Zen's defaults |
| [2026-11-13-presets](results/2026-11-13-presets/report.md) | The final presets (Performance as tested: 6 spare processes, later rejected) against Zen's defaults |
| [2026-11-13-ublock](results/2026-11-13-ublock/report.md) | uBlock Origin 1.76.0 against Zen alone, offline and on 8 live news sites (realweb); Balanced and Lightweight with uBlock Origin installed, compared with uBlock Origin alone in [report-vs-ubo.md](results/2026-11-13-ublock/report-vs-ubo.md) |
| [2026-11-13-everyday](results/2026-11-13-everyday/report.md) | uBlock Origin on, and on but trusting the sites, against Zen alone, on 7 everyday sites (realweb with `--sites everyday`), per site |
| [2026-11-13-scrolling](results/2026-11-13-scrolling/report.md) | The scroll feels (including a Firefox-defaults feel, later dropped as a duplicate of Sharp) and a square, edge-to-edge page, with the scrollfeel and scrollstress scenarios |
| [2026-11-14-glass](results/2026-11-14-glass/report.md) | The glass look in compact mode against compact mode alone, with a script of its own ([glass_bench.py](results/2026-11-14-glass/glass_bench.py)) |

All ran on Windows 11, Ryzen 5 5600X, 16 GB, Radeon RX 6800 XT, 2560x1440 at 300 Hz, Zen
1.24.1b, 5 runs per configuration, with no extensions unless the configuration installs one. The ablation ran before the burst-loading
metric and the rendering check were added, so its report lacks those rows. Its window and
frame rate were checked by hand afterwards: the median frame interval was 3.32 to 3.34 ms in all 30 sessions.
