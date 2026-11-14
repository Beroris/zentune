# Manual testing on real sites

The automated benchmark uses an offline workload so runs are repeatable. Real sites change
every day and need accounts, so these checks are manual. Use them to confirm that a preset
breaks nothing you rely on, and to spot-check performance on your own browsing.

Do each check twice: once with ZenTune restored (`zentune restore`) and once with the preset
applied, with Zen restarted in between. Use the same machine, Zen version and extensions.

## Compatibility checklist

| Area | What to do | Pass if |
|---|---|---|
| YouTube / streaming | Play a 1080p (or 4K) video for 2 minutes, seek, go fullscreen, open picture-in-picture | No stutter or black frames; right-click → "Stats for nerds" shows few dropped frames |
| DRM video | Play something on Netflix, Disney+ or Spotify | Plays (needs Widevine, which ZenTune never touches) |
| Google Docs / Sheets | Type for a minute, scroll a long doc, leave it in a background tab for 10 minutes, come back | Typing keeps up; the doc reconnects and is still editable |
| Web mail and chat | Gmail/Outlook and Slack/Discord in background tabs for 15 minutes | New messages and notifications still arrive |
| Video calls (WebRTC) | Join a test call (e.g. meet.google.com, or <https://test.webrtc.org>) with camera, mic and screen share | Audio and video both ways; screen share works; no echo or drop after switching tabs |
| Password manager | Built-in passwords and your extension (Bitwarden, 1Password ...) | Autofill and save prompts still appear |
| Extensions | Open each extension's popup and options page | All load and work |
| Downloads and uploads | Download a large file; upload a file to a web form | Both complete; the downloads panel works |
| Tabs and workspaces | Switch spaces, use essentials and pinned tabs, glance, split view, unload a tab from its context menu | All behave as without ZenTune |
| Sessions | Quit and restart Zen with 20+ tabs over several spaces | Every tab and space comes back |

## Performance spot checks

- **Memory:** open your usual set of tabs, wait 2 minutes, then open `about:processes`. Note the
  total, or Task Manager's "Memory" column summed for all `zen.exe` processes. `about:memory` →
  "Measure" gives a per-process breakdown.
- **Idle CPU:** with your usual tabs, leave Zen alone for 2 minutes, then watch
  `about:processes` (CPU column) or Task Manager for 1 minute.
- **Tab switching:** go back to a tab you haven't touched for 10 minutes and note whether
  content appears instantly or after a blank moment.
- **Profiling:** for anything that feels slower, record a profile at <https://profiler.firefox.com>
  (Zen supports the profiler; enable the toolbar button from the profiler page). Attach it to
  the issue.

## Reporting

Open an issue with:
- your OS, CPU, RAM and GPU
- your Zen version (`about:support` → Application Basics)
- your extensions
- the preset
- what you tested, with numbers from both runs

A regression report with a profiler link is the most useful contribution there is.
