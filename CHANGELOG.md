# Changelog

All notable changes to ZenTune are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[semantic versioning](https://semver.org/).

## [1.0.0] - 2027-01-01

### Added
- `zentune` command-line tool (Python 3.11+, standard library only) for Windows, macOS and Linux:
  - `profiles`, `presets`, `explain`, `audit`, `diff`, `apply`, `restore`, `status`,
    `backups`, `export`.
  - Applies a preset as one marked block in user.js and leaves every other line alone.
  - Refuses to run while Zen has the profile open, backs up user.js and prefs.js first, and
    asks before changing anything.
  - Restore removes the block and puts prefs.js back as it was, keeping any value changed
    since.
  - Stops and explains when its block in user.js or its record of a profile is damaged or
    missing, instead of guessing which lines are yours.
  - `restore --backup latest` is the backup the last `apply` made. A backup that was cut off
    while it was made is never used.
- Presets, checked against Zen 1.24.1b (Firefox 159.0.1):
  - **Balanced**: one spare content process instead of three; on Linux, low-memory tab
    unloading.
  - **Lightweight**: Balanced plus one content process per site.
  - **Performance**: Zen's defaults. No responsiveness candidate beat them clearly, and the
    preset says so instead of shipping a placebo.
- A catalogue of 57 prefs, with Zen's default, the tradeoff and the evidence for each. It covers
  every pref in a preset, scroll feel or look, plus prefs studied and left out (obsolete, placebo,
  or measured without effect), many of them from Betterfox.
- `zentune audit`: finds user.js lines that do nothing, have the wrong type, repeat, or weaken a
  protection, using a snapshot of Zen 1.24.1b's 6,144 pref defaults.
- `zentune bench`: a reproducible benchmark harness that drives Zen over Marionette with an
  offline workload. It covers startup, idle, 10 and 30 tabs, tab switching, closing tabs,
  new tabs, scrolling and video, with repeated interleaved runs and a Mann-Whitney U report.
- Scroll feels, separate from the presets because they are taste rather than speed:
  `--scroll sharp|instant|natural` on `apply`, `diff` and `export`. They are based on
  Smoothfox's options, minus what Zen already sets, and each one's motion is measured. No
  scrolling pref is in a preset: Zen dropped no frames in the tests, even with every CPU thread
  busy, and a square, edge-to-edge page changed nothing.
- Looks, optional and combinable with any preset: `--look sidebar-buttons|no-top-bar|flat|no-dim|status-pill|quick|glass`
  on `apply`, `diff` and `export`. Each is one or more of Zen's about:config-only prefs, such
  as keeping the window buttons in the sidebar and removing the strip above the page.
  `zentune status` shows the looks applied, and applying without `--look` removes them.
- `zentune audit` reports whether a content blocker is installed, and recommends uBlock Origin
  if not.
- Benchmark harness:
  - installs extensions into the test profiles (`+file.xpi` in a configuration, or
    `--extension`)
  - can compare against any configuration (`--reference`)
  - can build a configuration from presets and feels (`@lightweight`, `@natural`)
  - three opt-in scenarios: `scrollfeel` (distance and duration of wheel notches),
    `scrollstress` (scrolling with every CPU thread busy), and `realweb` (live sites, for
    measuring content blockers: ad-heavy news sites, or `--sites everyday` for AI sites,
    Google, YouTube, Wikipedia and localhost, with memory, CPU and requests per site)
  - `trust-sites` in a configuration sets uBlock Origin to trust the sites under test
  - times how long a burst of new tabs takes to load
  - detects a switched-off display and drops the affected rendering numbers
- Benchmark results for Windows 11 in `benchmarks/results/`: single prefs, the presets, the
  scroll feels, and uBlock Origin offline and on live news sites, with and without the presets,
  and on everyday sites, with and without trusting them, and the glass look's cost.
- The README recommends uBlock Origin, with its measured savings and costs, and shows that
  switching it off for sites without ads doesn't make them lighter.
- Documentation: how ZenTune edits a profile, the preferences reference, compatibility,
  benchmark methodology and manual test procedures.
- Unit tests and GitHub Actions on Windows, macOS and Linux.
- A form on GitHub for reporting a problem.
