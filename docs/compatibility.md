# Compatibility

## Zen versions

ZenTune's catalogue was checked against **Zen 1.24.1b (Firefox 159.0.1)**. It holds a
snapshot of that build's 6,144 pref defaults, and the benchmarks ran on it.

On another Zen version ZenTune still works, but more cautiously:
- `zentune apply` warns that the version differs.
- It writes every preset value, even ones the snapshot says are already the default, because
  a default may have changed.
- `zentune audit` labels "unknown pref" and "same as default" findings as based on 1.24.1b.

Zen changes prefs often. Each of ZenTune's prefs is a Gecko pref, not a Zen one, so it is less
likely to move. Still:
- After a big Zen update, run `zentune status` and `zentune audit`.
- If a value suddenly has no effect, `zentune restore` and open an issue.

## Operating systems

| | Windows 10/11 | macOS | Linux |
|---|---|---|---|
| Profile detection | `%APPDATA%\zen` | `~/Library/Application Support/zen` | `~/.zen`, `~/.config/zen` (Zen 1.19+), Flatpak `~/.var/app/app.zen_browser.zen/.zen` and `.../config/zen` |
| "Is Zen running?" check | `parent.lock` held open | `.parentlock` lock and `lock` symlink | same as macOS |
| Presets apply | yes | yes | yes |
| `browser.tabs.unloadOnLowMemory` | skipped (already on) | skipped (already on) | set |
| Benchmarked | yes, Windows 11 | not yet | not yet |
| Benchmark harness runs | yes | yes (memory as Gecko reports it) | yes (RSS, PSS, USS) |

The unit tests run on all three in CI. The benchmark results so far come from one Windows PC
(see [benchmarks/](../benchmarks/)). Results from macOS and Linux are very welcome.

If ZenTune can't find your profile (a portable install, or `-profile` on the command line),
pass it explicitly: `zentune apply balanced --profile "D:\path\to\profile"`.

## Other user.js files (Betterfox, arkenfox, your own)

ZenTune only ever edits its own marked block at the end of user.js. Everything else stays as
it was, so it works alongside Betterfox, arkenfox or a hand-written file.
- **Conflicts.** If your user.js (or about:config) already sets a pref a preset wants,
  ZenTune keeps your value and says so. `--override` makes ZenTune's block win.
- **Audit.** `zentune audit` reviews the rest of your user.js against Zen's defaults. It points
  out lines that:
  - do nothing (already the default, locked by Zen, or for a pref Firefox has removed, such as
    `content.notify.interval`)
  - have the wrong type, so Zen ignores them
  - set the same pref twice
  - lower a protection (Safe Browsing, sandbox, site isolation, certificate checks, HTTPS)

Notes on Betterfox with Zen, from Zen's issue tracker and Betterfox's repository:
- Betterfox's Zen file ("BetterZen", v148) has no performance section. Its prefs are privacy and
  annoyance settings.
- It sets `browser.cache.disk.enable=false` and `browser.sessionstore.interval=60000`. ZenTune
  studied both and left them out (see [preferences.md](preferences.md)).
- Zen issue #14641 traces tabs turning into blank new tabs to Betterfox's clear-on-shutdown
  prefs.
- Zen's maintainers point at user.js files when Zen prefs are being overridden on every start
  (#13409, #16449). That's one reason ZenTune keeps its block separate, marked and removable.

## Looks, userChrome.css and mods

The looks (`--look`) are Zen's own about:config prefs; ZenTune writes no CSS and installs no
mods. They work alongside userChrome.css and Zen mods, which can restyle the same parts of the
window: if a mod already moves the window buttons or restyles the status bar, use the mod or
the look, not both. Two of them (`zen.view.experimental-force-window-controls-left` and
`zen.view.experimental-no-window-controls`) are marked experimental by Zen and may change in an
update. On macOS the window buttons are already in the sidebar, so ZenTune skips that pref there.

## Known Zen issues that look like performance problems

Not every slowdown is fixable with prefs:
- **Zen 1.24.1b and 1.24.2b leak closed popup windows** (#16587). Each sign-in popup, OAuth
  window or `window.open` that closes leaves about 6 MB in the main process. After a few hours
  garbage-collection pauses can reach seconds. It is fixed on Zen's dev branch (PR #16594).
  Until a release has the fix, restarting Zen now and then is the remedy. No pref helps.
- **Video stutter with Mica** (#15580) is unconfirmed. Turning Mica off changed nothing in
  ZenTune's video test (see `widget.windows.mica` in [preferences.md](preferences.md)), but
  it's harmless to try on your GPU.
- Older Library, boost-animation and workspace-switching CPU issues (#15299, #15720, #15759,
  #11851) are fixed in current releases. Update Zen before tuning it.

## Sync, policies and extensions

- **Firefox Sync** doesn't sync any pref ZenTune sets, so each computer needs its own `apply`.
- **Enterprise policies** (`policies.json`) can lock prefs. ZenTune detects locked prefs and
  skips them.
- **Extensions** are unaffected. ZenTune doesn't change anything about how extensions run.
- **uBlock Origin** works with every preset and scroll feel. The presets were benchmarked with
  it installed too, and kept their gains (benchmarks/results/2026-11-13-ublock/,
  report-vs-ubo.md). `zentune audit` reports whether you have a content blocker. It recognises
  uBlock Origin, uBlock Origin Lite, AdGuard, Adblock Plus, AdBlock and Ghostery. If you have
  none, it recommends uBlock Origin. ZenTune never installs extensions itself.

## What ZenTune never changes

The presets never touch Safe Browsing, the sandbox, site isolation (Fission), certificate
checks (OCSP, CRLite, pinning), TLS versions, HSTS, mixed-content blocking, HTTPS-First,
extension signing, the blocklist or updates. A test checks that none of these is in a preset.

ZenTune never deletes your data: not history, cookies, sessions, caches or extensions. Restore
removes only what ZenTune itself wrote.
