<img src="assets/icon.svg" width="64" height="64" alt="">

# ZenTune

Performance presets for [Zen Browser](https://zen-browser.app), with the receipts.

Most "speed up your browser" user.js files are 100 lines of folklore: prefs Firefox removed years
ago, values it clamps, caches that were never the bottleneck. ZenTune went the other way. Every
candidate was benchmarked against Zen's defaults, five runs each, on an offline workload, and only
prefs with a statistically clear effect made it in. **That left two prefs**, plus a Linux-only
switch that turns on what Firefox already does on Windows and macOS. Everything else was studied
and written down, with the reason it was left out.

ZenTune is a small command-line tool for Windows, macOS and Linux. It:
- shows exactly what a preset would change, and what you already set yourself
- backs up your profile before touching it, and refuses to run while Zen has it open
- writes one clearly marked block in user.js and leaves the rest of the file alone
- undoes itself properly. Deleting user.js lines doesn't undo them (see
  [how it works](docs/how-it-works.md)).

It needs no admin rights, installs no service and runs nothing in the background. It never
touches Safe Browsing, sandboxing, site isolation, certificate checks, HTTPS protections or
updates, and never deletes your data.

ZenTune is an independent project, not made by or affiliated with the Zen team.

## Results

Measured on one PC: Windows 11, Ryzen 5 5600X, 16 GB, Radeon RX 6800 XT, 300 Hz display, Zen
1.24.1b. Five interleaved runs per preset, compared with Zen's defaults in the same session.
Memory is the private working set, the number in Task Manager's "Memory" column, summed over
every Zen process.

| | Zen defaults | Balanced | Lightweight |
|---|---|---|---|
| Memory at idle | 316 MiB | **299 MiB** (−5.5%) | **298 MiB** (−5.7%) |
| Memory with 10 tabs | 519 MiB | **503 MiB** (−2.9%) | **502 MiB** (−3.2%) |
| Memory with 30 tabs on 10 sites | 874 MiB | 862 MiB (n.s.) | **639 MiB** (−27%) |
| Memory 30 s after closing them | 241 MiB | 223 MiB (n.s.) | **212 MiB** (−12%) |
| Zen processes with 30 tabs | 41 | **39** | **19** |
| 30 background tabs, until all loaded | 753 ms | 767 ms (n.s.) | **566 ms** (−25%) |
| CPU with 30 tabs open | 1.71% of a core | 1.74% (n.s.) | **1.49%** (−13%) |
| Switching to the oldest tab, 90th percentile | 9.8 ms | 9.5 ms (n.s.) | **8.7 ms** (−11%) |
| Startup, scrolling, video, new tabs | | no real change | no real change |

**Bold** means p = 0.008, the clearest result 5-against-5 runs can give, and a change bigger
than that metric's noise floor. "n.s." means not significant. Full tables, raw data and the
earlier single-pref runs:
[benchmarks/results/](benchmarks/results/).

Some honest caveats:
- **Memory savings are modest unless you keep many tabs of the same sites.** That's where
  Lightweight's one-process-per-site pays off. With one tab per site it saves the same as
  Balanced.
- **Lightweight's speed gains come from starting fewer processes.** Its cost doesn't show up
  on these test pages: tabs of the same site share a process, so one heavy page can slow its
  siblings.
- **The Performance preset is Zen's defaults.** Three prefs were tested purely for speed:
  caching tab layers, keeping more spare processes and turning off Mica. None was clearly
  faster, and the extra spares cost memory. If that seems anticlimactic: Zen and Firefox are
  already well tuned, and that is good news.
- **One machine.** Your numbers will differ. `zentune bench` lets you measure your own.

## Install

ZenTune needs Python 3.11 or newer and nothing else.

```
pipx install https://github.com/Beroris/zentune/archive/refs/tags/v1.0.0.zip
```

No pipx? `python -m pip install --user` with the same link works too. What changed in each
version is on the [releases page](https://github.com/Beroris/zentune/releases).

To install the newest code instead, or to change it:

```
git clone https://github.com/Beroris/zentune
cd zentune
pipx install .
```

Or run it without installing, from the repository folder:

```
PYTHONPATH=src python -m zentune --help                 # macOS, Linux
$env:PYTHONPATH="src"; python -m zentune --help         # Windows PowerShell
```

## Use

Quit Zen first. ZenTune won't change a profile that Zen has open.

```
zentune presets                 # what each preset sets
zentune diff balanced           # what it would change in your profile (changes nothing)
zentune apply balanced          # back up, show the plan, ask, then apply
zentune status                  # is ZenTune applied, and has anything drifted?
zentune restore                 # undo it
```

More:

```
zentune profiles                # list profiles; pick one with --profile
zentune audit                   # review your existing user.js (Betterfox, arkenfox, your own)
zentune explain <pref|preset>   # why a pref is in, or why it was left out
zentune backups                 # list backups; restore one with: zentune restore --backup latest
zentune export lightweight      # print a preset as a plain user.js snippet
zentune apply balanced --scroll natural   # also change how the wheel feels (see below)
zentune apply balanced --look no-top-bar,flat   # and how Zen looks (see below)
```

`apply` picks Zen's default profile unless you pass `--profile`. If you already set a pref a
preset wants, ZenTune keeps your value and tells you; `--override` makes the preset win.
Changes take effect the next time Zen starts.

## Presets

| | Balanced | Lightweight | Performance |
|---|---|---|---|
| For | everyone; the safe default | many tabs, less RAM | the curious |
| Spare content processes (`dom.ipc.processPrelaunch.fission.number`) | 1 (Zen: 3) | 1 | Zen's default |
| Processes per site (`dom.ipc.processCount.webIsolated`) | Zen's default (4) | 1 | Zen's default |
| Unload tabs when memory is low (`browser.tabs.unloadOnLowMemory`), Linux only | on | on | Zen's default |
| Cost | Opening many new sites at once may be a little slower (not significant in tests) | A heavy or hung page can slow or freeze other tabs of the same site | none |

- **Balanced** keeps one spare process ready instead of three.
- **Lightweight** also runs each site's tabs in one process instead of up to four. Different
  sites still stay in different processes, so site isolation is unchanged.
- **Performance** changes nothing (see above). It exists so that a pref that proves itself
  has a home.
- **Linux:** both Balanced and Lightweight turn on Firefox's low-memory tab unloader, which
  Firefox already uses on Windows and macOS. This one is *not benchmarked*: the harness
  doesn't fill memory on purpose, and it has only run on Windows so far.

Every pref, what it does, what it costs and the measurements behind it:
**[docs/preferences.md](docs/preferences.md)**. That page also covers the prefs that were studied
and left out, from `content.notify.interval` (removed from Firefox) to disk-cache and HTTP
connection tweaks. If you'd rather not run ZenTune, plain user.js files for each preset are in
[configs/](configs/). Removing those lines later won't undo them, though.

## The biggest speedup isn't a pref

It's [uBlock Origin](https://addons.mozilla.org/firefox/addon/ublock-origin/). Zen ships
without a content blocker, and on the modern web that matters more than any pref. The same
benchmark opened 8 ad-heavy news sites at once (Daily Mail, CNN, Forbes, weather.com and
others), with and without uBlock Origin 1.76.0 on its default lists:

| 8 news sites open | Zen | Zen + uBlock Origin |
|---|---|---|
| Network requests | 4,484 | **1,224** (−73%) |
| Data downloaded | 24.1 MB | **4.7 MB** (−80%) |
| CPU, after loading | 128% of a core | **53%** (−58%) |
| Memory | 3,308 MiB | **1,658 MiB** (−50%) |
| Until all loaded | 5.0 s | **4.2 s** (−16%, p = 0.03) |
| Slow frames scrolling a news page | 0.26% | **0%** |

It isn't free. The offline test pages have nothing to block, so they show only its cost:
- memory: about 60 MiB more at idle, 200 MiB more with 30 tabs open
- opening a new site: 9 ms slower
- 10 background tabs at once: 0.6 s to load instead of 0.3 s
- with 30 tabs open: 0.6% of a core more CPU

Startup, idle CPU, tab switching, scrolling and video stayed the same or within a millisecond.
On real pages, it more than pays that back.

The presets keep their gains with uBlock Origin installed. Lightweight with uBlock Origin used
less memory with 30 tabs open (786 MiB) than plain Zen did (873 MiB), and loaded them faster
(603 ms against 767).

**Should you switch it off for sites without ads?** Not for speed. A second test opened 7
sites people keep open, all signed out: ChatGPT, Perplexity, Copilot, Google, YouTube,
Wikipedia and a page on localhost. Each ran three ways: without uBlock Origin, with it, and with
it set to trust all 7 sites (switched off for them):

| 7 everyday sites | Zen | uBlock Origin | uBlock Origin, sites trusted |
|---|---|---|---|
| Memory | 1,175 MiB | 1,350 MiB | 1,390 MiB |
| CPU | 24% of a core | 25% (no clear change) | 28% |
| Until all loaded | 3.4 s | 3.4 s (no clear change) | 4.3 s (no clear change) |

On these sites uBlock Origin costs about 175 MiB and no measurable speed. Trusting them didn't
give that back. Most of it is uBlock Origin's own process holding its filter lists (about
90 MiB), plus bookkeeping in the browser process, and both stay whatever you trust. Trusted, the
sites' embedded ad and tracking frames came back too (24 MiB of them, against none with
uBlock Origin on). Trust a site only if uBlock Origin breaks it. Claude.ai and Google search
results couldn't be tested: both turn automated browsers away.

`zentune audit` tells you whether you have a content blocker. ZenTune itself only writes prefs
and never installs anything. The real-site test is opt-in, because it needs the internet and
live pages vary. How it works, and its caveats, are in
[benchmarks/README.md](benchmarks/README.md#extensions-and-real-sites).

## Smoother scrolling

Zen already scrolls without dropping frames, at least on the test PC. Across every
configuration tested, not one frame came more than 1.5 times the 300 Hz refresh interval late.
That held with every CPU thread kept busy and ten live pages running in background tabs. A
square, edge-to-edge page, a popular "smoothness" tweak, changed nothing either. There is no
smoothness pref to add, so no preset touches scrolling.

What you *can* change is how the wheel feels: how far a notch goes and how it comes to a stop.
That's taste, so it's a separate option you can add to any preset:

```
zentune apply balanced --scroll sharp
```

| Feel | One notch scrolls | and stops after | Like |
|---|---|---|---|
| `zen` (default) | 102 px | 0.50 s | a spring: it glides to a stop |
| `sharp` | 102 px | 0.20 s | plain Firefox on Windows: crisp, no tail |
| `instant` | 140 px | 0.21 s | sharp, but farther per notch |
| `natural` | 153 px | 0.51 s | Zen's glide, but farther per notch |

The feels come from [Smoothfox](https://github.com/yokoffing/Betterfox/blob/main/Smoothfox.js),
minus what Zen already sets. The numbers are for Windows' default of 3 lines per notch. A notch
goes farther if you raise that in Windows' mouse settings. None of the feels dropped a frame,
under load or not. They apply on Windows and Linux; on macOS, Zen keeps Firefox's own wheel
settings, and ZenTune leaves those alone. If your user.js already sets these prefs (a Smoothfox block, say), ZenTune keeps your
values unless you pass `--override`.

## Looks

Zen has a handful of layout and style switches that only exist in about:config. ZenTune can set
them for you, on top of any preset and scroll feel. Pick as many as you like:

```
zentune apply balanced --look no-top-bar,flat
```

| Look | What it does |
|---|---|
| `sidebar-buttons` | Minimise, maximise and close sit at the top of the sidebar, as on macOS, instead of in a strip above the page. |
| `no-top-bar` | `sidebar-buttons`, plus the strip above the page goes: the page runs right to the top of the window. |
| `flat` | The page fills the window: no gap around it, no rounded corners. |
| `no-dim` | Windows you aren't using keep their colours instead of greying out. |
| `status-pill` | The link preview at the bottom becomes a rounded pill in your theme's colour. |
| `quick` | Snappier workspace and Glance animations, an instant compact sidebar, no download animation. |
| `glass` | A frosted, see-through sidebar and address bar. Best in compact mode, where the sidebar floats over the page. Measured: as smooth as without, about 4% of a CPU core more while scrolling. |

A single sidebar with the window buttons in it and nothing above the page is
`--look no-top-bar,flat`. Each look is a pref Zen itself reads; ZenTune doesn't add CSS or
install mods, so your userChrome.css and Zen mods keep working. Zen marks the two window-button
prefs as experimental, so a Zen update could change them; `zentune status` will tell you. Looks
are optional and nothing in a preset depends on them: `zentune apply balanced` without `--look`
removes them again. `zentune explain flat` shows what a look sets.

## What about my Betterfox user.js?

ZenTune leaves it alone and works alongside it. `zentune audit` tells you which of its lines do
nothing on Zen 1.24.1b, which are the wrong type, and which lower a protection. Betterfox's
Zen-specific file has no performance section at all. See [compatibility](docs/compatibility.md).

## Undo and uninstall

- `zentune restore` removes ZenTune's block from user.js and puts prefs.js back the way it was
  before ZenTune, value by value. If something else changed one of those prefs since (you,
  Zen, an extension), that change is kept and listed.
- `zentune restore --backup latest` copies user.js and prefs.js back, verbatim, from the backup
  that the last `zentune apply` made.
- To uninstall: run `zentune restore` on every profile you applied it to, then
  `pipx uninstall zentune`. Delete the `zentune` folder inside the profile if you want; it only
  holds backups and state.

Details: [docs/how-it-works.md](docs/how-it-works.md).

## Benchmarks

The benchmark harness is part of the tool, so you can check the claims on your own machine:

```
zentune bench run --length medium --runs 5 --configs baseline,balanced,lightweight,performance
```

It drives Zen through its built-in automation interface (Marionette), on a fresh copy of a test
profile, never your own. The workload is generated offline, and the harness keeps the screen on.
It takes about 4 minutes per run (80 minutes for the line above); leave the PC alone meanwhile.
Method, metrics and limits: [benchmarks/README.md](benchmarks/README.md). Real-site checks
(YouTube, Docs, video calls): [docs/manual-testing.md](docs/manual-testing.md).

## Compatibility

Checked against Zen 1.24.1b (Firefox 159.0.1). It works on later versions, with a note that the
defaults may have moved. Benchmarked so far only on Windows 11. More in
[docs/compatibility.md](docs/compatibility.md).

## Contributing

New prefs need numbers; see [CONTRIBUTING.md](CONTRIBUTING.md). A result showing that a pref
does nothing is just as useful as one showing that it helps.

## Licence

MIT. See [LICENSE](LICENSE).
