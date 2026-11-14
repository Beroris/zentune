# Benchmark: 2026-11-13-ublock

> **Note, added after the run:** the real-site scrolling rows scrolled weather.com, the last site opened, not the first: Zen inserts each background tab next to the current one. The harness now scrolls the first site.

| | |
|---|---|
| Zen | 1.24.1b (Firefox 159.0.1, build 20261106124806) |
| OS | Windows-11-10.0.26200-SP0 |
| CPU | AMD Ryzen 5 5600X 6-Core Processor              (6 cores / 12 threads) |
| RAM | 15.9 GB |
| GPU | AMD Radeon RX 6800 XT (driver 32.0.21045.16010), compositor WebRender Layer Compositor |
| Display | 2560x1440 @ 300 Hz |
| Power plan | None |
| Extensions | ubo: uBlock Origin 1.76.0; baseline: none; balanced-ubo: uBlock Origin 1.76.0; lightweight-ubo: uBlock Origin 1.76.0 |
| Workload | ZenTune offline workload v1, scenarios: startup, idle, tabs, switch, close, newtab, scroll, video, realweb |
| Runs | 5 per configuration, interleaved; failed sessions: ubo 0, baseline 0, balanced-ubo 0, lightweight-ubo 0 |
| Rendering check | sessions whose frames didn't match the monitor's refresh rate (their scrolling and paint timings are left out): ubo 0, baseline 0, balanced-ubo 0, lightweight-ubo 0 |
| ZenTune | 0.1.0 |

Medians over runs, with the interquartile range in brackets. Δ is the change of the median against **ubo**; p is the exact two-sided Mann-Whitney U test. A result counts only when p < 0.05 and Δ is bigger than the metric's noise floor. Scroll-feel rows describe the motion and get no verdict.

The real-sites rows load live websites, so ads and page content differ from run to run, and they are noisier than the offline rows.

**ubo**: extension `ublock_origin-1.76.0.xpi`
**balanced-ubo**: `dom.ipc.processPrelaunch.fission.number=1`, extension `ublock_origin-1.76.0.xpi`
**lightweight-ubo**: `dom.ipc.processPrelaunch.fission.number=1`, `dom.ipc.processCount.webIsolated=1`, extension `ublock_origin-1.76.0.xpi`

| Metric | ubo | baseline | balanced-ubo | lightweight-ubo |
|---|---|---|---|---|
| Startup: first paint (ms) | 521 [519–531] | 524 [515–540]<br>Δ +0.6%, p=0.841 | 534 [530–542]<br>Δ +2.6%, p=0.310 | 528 [528–532]<br>Δ +1.4%, p=0.421 |
| Startup: session restored (ms) | 578 [578–590] | 580 [572–592]<br>Δ +0.3%, p=0.802 | 594 [588–600]<br>Δ +2.8%, p=0.278 | 587 [586–588]<br>Δ +1.6%, p=0.500 |
| Idle CPU (1 tab) (% core) | 0.27 [0.26–0.28] | 0.27 [0.26–0.27]<br>Δ -2.9%, p=0.548 | 0.27 [0.26–0.28]<br>Δ -1.5%, p=1.000 | 0.26 [0.26–0.27]<br>Δ -5.1%, p=0.341 |
| CPU with 10 tabs (1 foreground) (% core) | 0.71 [0.71–0.71] | 0.50 [0.48–0.51]<br>Δ -29.1%, p=0.008 **better** | 0.71 [0.70–0.71]<br>Δ -0.6%, p=0.460 | 0.71 [0.70–0.71]<br>Δ -0.7%, p=0.254 |
| Processes with 10 tabs (count) | 21 [21–21] | 21 [21–21]<br>Δ +0.0%, p=1.000 | 19 [19–19]<br>Δ -9.5%, p=0.008 **better** | 19 [19–19]<br>Δ -9.5%, p=0.008 **better** |
| Opening background tabs up to 10: until all loaded (ms) | 592 [588–597] | 298 [297–303]<br>Δ -49.7%, p=0.016 **better** | 610 [499–614]<br>Δ +3.1%, p=0.548 | 608 [608–612]<br>Δ +2.8%, p=0.008 |
| CPU with 30 tabs (1 foreground) (% core) | 2.49 [2.48–2.51] | 1.87 [1.83–1.89]<br>Δ -24.9%, p=0.008 **better** | 2.46 [2.46–2.49]<br>Δ -1.2%, p=0.310 | 2.28 [2.28–2.30]<br>Δ -8.5%, p=0.008 |
| Processes with 30 tabs (count) | 41 [41–41] | 41 [41–41]<br>Δ +0.0%, p=1.000 | 39 [39–39]<br>Δ -4.9%, p=0.008 **better** | 19 [19–19]<br>Δ -53.7%, p=0.008 **better** |
| Opening background tabs up to 30: until all loaded (ms) | 921 [918–922] | 767 [761–781]<br>Δ -16.7%, p=0.008 **better** | 957 [955–960]<br>Δ +3.9%, p=0.151 | 603 [595–616]<br>Δ -34.5%, p=0.008 **better** |
| Tab switch to the oldest background tab: layers ready, median (ms) | 7.1 [7.1–7.1] | 6.8 [6.7–6.8]<br>Δ -3.9%, p=0.008 | 7.2 [7.0–7.3]<br>Δ +2.1%, p=0.690 | 7.1 [7.0–7.2]<br>Δ -0.0%, p=0.841 |
| Tab switch to the oldest background tab: painted, median (ms) | 11.6 [11.5–11.6] | 11.0 [10.8–11.4]<br>Δ -5.1%, p=0.056 | 11.6 [11.2–11.7]<br>Δ +0.1%, p=1.000 | 10.8 [10.8–11.3]<br>Δ -7.0%, p=0.056 |
| Tab switch to the oldest background tab: layers ready, 90th percentile (ms) | 9.6 [9.4–9.8] | 9.0 [9.0–9.1]<br>Δ -5.9%, p=0.016 **better** | 9.7 [9.6–9.7]<br>Δ +0.5%, p=0.841 | 9.3 [9.1–9.6]<br>Δ -3.7%, p=0.222 |
| Tab switch between recent tabs: layers ready, median (ms) | 5.8 [5.8–5.9] | 5.7 [5.7–5.8]<br>Δ -1.3%, p=0.222 | 5.8 [5.6–5.9]<br>Δ +0.2%, p=0.690 | 5.9 [5.8–5.9]<br>Δ +1.8%, p=0.421 |
| Tab switch between recent tabs: painted, median (ms) | 9.4 [9.3–10.1] | 8.0 [8.0–8.1]<br>Δ -14.9%, p=0.095 | 8.2 [8.0–8.3]<br>Δ -12.9%, p=0.548 | 9.4 [9.1–9.5]<br>Δ -0.6%, p=0.841 |
| Tab switch between recent tabs: layers ready, 90th percentile (ms) | 6.5 [6.5–6.6] | 6.6 [6.0–6.8]<br>Δ +1.5%, p=1.000 | 6.3 [6.3–6.4]<br>Δ -2.8%, p=0.095 | 6.7 [6.4–6.8]<br>Δ +2.3%, p=0.841 |
| Tab switches that had to reload (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| New tab on a new site, until loaded (ms) | 55.9 [55.4–56.2] | 47.2 [45.8–48.1]<br>Δ -15.6%, p=0.008 **better** | 54.3 [53.5–54.3]<br>Δ -2.9%, p=0.016 | 55.4 [55.4–55.8]<br>Δ -1.0%, p=0.841 |
| Scrolling: 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Scrolling: frames over 1.5x vsync (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| Scrolling CPU (% core) | 8.67 [8.45–8.73] | 8.61 [8.25–8.77]<br>Δ -0.7%, p=0.841 | 8.64 [8.60–8.67]<br>Δ -0.4%, p=0.841 | 8.68 [8.66–8.70]<br>Δ +0.1%, p=0.690 |
| Video playback CPU (% core) | 12.74 [12.73–12.76] | 12.68 [12.55–12.80]<br>Δ -0.5%, p=0.841 | 12.90 [12.85–12.93]<br>Δ +1.2%, p=0.421 | 12.82 [12.80–12.91]<br>Δ +0.6%, p=0.310 |
| Video dropped frames (%) | 0.18 [0.18–0.18] | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 |
| Real sites: opening 8 at once, until all loaded (ms) | 4,206 [4,112–4,217] | 5,035 [4,342–5,805]<br>Δ +19.7%, p=0.032 **worse** | 4,202 [4,074–4,234]<br>Δ -0.1%, p=0.841 | 4,213 [4,060–4,221]<br>Δ +0.2%, p=1.000 |
| Real sites: tabs still loading after 60 s (count) | 0 [0–0] | 0 [0–0]<br>Δ +0.0%, p=1.000 | 0 [0–0]<br>Δ +0.0%, p=1.000 | 0 [0–0]<br>Δ +0.0%, p=1.000 |
| Real sites: network requests (count) | 1224 [1221–1229] | 4484 [3626–4646]<br>Δ +266.3%, p=0.008 **worse** | 1219 [1218–1219]<br>Δ -0.4%, p=0.230 | 1222 [1218–1222]<br>Δ -0.2%, p=0.444 |
| Real sites: data downloaded (MB) | 4.69 [4.03–9.34] | 24.09 [20.93–28.55]<br>Δ +413.3%, p=0.008 **worse** | 9.30 [4.08–9.35]<br>Δ +98.1%, p=0.690 | 4.75 [4.23–9.33]<br>Δ +1.2%, p=1.000 |
| Real sites: CPU with 8 sites open (1 foreground) (% core) | 53.16 [52.95–53.66] | 127.74 [104.88–129.56]<br>Δ +140.3%, p=0.008 **worse** | 53.04 [52.92–53.85]<br>Δ -0.2%, p=0.841 | 53.45 [52.97–53.52]<br>Δ +0.5%, p=1.000 |
| Real sites: scrolling a news page, 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Real sites: scrolling a news page, frames over 1.5x vsync (%) | 0.00 [0.00–0.00] | 0.26 [0.26–0.43]<br>Δ +inf%, p=0.008 **worse** | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| Memory, Idle (working set) (MiB) | 813 [811–815] | 743 [743–744]<br>Δ -8.6%, p=0.008 **better** | 741 [717–742]<br>Δ -8.9%, p=0.008 **better** | 739 [738–739]<br>Δ -9.1%, p=0.008 **better** |
| Memory, 10 tabs (working set) (MiB) | 1,521 [1,519–1,524] | 1,364 [1,363–1,370]<br>Δ -10.3%, p=0.008 **better** | 1,436 [1,423–1,444]<br>Δ -5.6%, p=0.008 **better** | 1,451 [1,447–1,451]<br>Δ -4.6%, p=0.008 **better** |
| Memory, 30 tabs (working set) (MiB) | 2,785 [2,780–2,786] | 2,478 [2,468–2,565]<br>Δ -11.0%, p=0.008 **better** | 2,717 [2,715–2,813]<br>Δ -2.4%, p=0.421 | 1,606 [1,598–1,705]<br>Δ -42.3%, p=0.008 **better** |
| Memory, 30 s after closing tabs (working set) (MiB) | 650 [639–652] | 634 [630–798]<br>Δ -2.4%, p=0.421 | 571 [570–803]<br>Δ -12.2%, p=0.421 | 565 [565–801]<br>Δ -13.0%, p=0.421 |
| Memory, Video playing (working set) (MiB) | 768 [764–781] | 746 [735–963]<br>Δ -2.9%, p=0.421 | 698 [690–970]<br>Δ -9.1%, p=0.421 | 704 [689–971]<br>Δ -8.3%, p=0.421 |
| Memory, 8 real sites (working set) (MiB) | 2,881 [2,855–2,902] | 6,027 [5,876–6,184]<br>Δ +109.2%, p=0.008 **worse** | 2,792 [2,786–3,064]<br>Δ -3.1%, p=0.421 | 2,831 [2,791–3,097]<br>Δ -1.8%, p=0.421 |
| Memory, Idle (private working set) (MiB) | 377 [375–378] | 317 [317–318]<br>Δ -15.8%, p=0.008 **better** | 358 [311–360]<br>Δ -5.1%, p=0.008 **better** | 357 [357–357]<br>Δ -5.2%, p=0.008 **better** |
| Memory, 10 tabs (private working set) (MiB) | 636 [635–639] | 522 [521–526]<br>Δ -17.9%, p=0.008 **better** | 606 [588–611]<br>Δ -4.7%, p=0.008 **better** | 620 [617–620]<br>Δ -2.4%, p=0.016 **better** |
| Memory, 30 tabs (private working set) (MiB) | 1,074 [1,061–1,078] | 873 [871–920]<br>Δ -18.7%, p=0.008 **better** | 1,062 [1,049–1,115]<br>Δ -1.1%, p=0.690 | 786 [781–851]<br>Δ -26.8%, p=0.008 **better** |
| Memory, 30 s after closing tabs (private working set) (MiB) | 271 [266–276] | 270 [270–355]<br>Δ -0.3%, p=0.841 | 250 [249–405]<br>Δ -7.9%, p=0.421 | 247 [247–403]<br>Δ -8.9%, p=0.421 |
| Memory, Video playing (private working set) (MiB) | 315 [310–315] | 286 [285–382]<br>Δ -9.2%, p=0.421 | 294 [289–434]<br>Δ -6.6%, p=0.421 | 295 [292–435]<br>Δ -6.3%, p=0.421 |
| Memory, 8 real sites (private working set) (MiB) | 1,658 [1,640–1,664] | 3,308 [3,249–3,436]<br>Δ +99.5%, p=0.008 **worse** | 1,631 [1,626–1,732]<br>Δ -1.6%, p=0.421 | 1,655 [1,631–1,769]<br>Δ -0.1%, p=0.690 |
| Memory, Idle (private bytes) (MiB) | 636 [636–641] | 576 [557–576]<br>Δ -9.5%, p=0.008 **better** | 597 [595–602]<br>Δ -6.2%, p=0.008 **better** | 595 [578–599]<br>Δ -6.5%, p=0.008 **better** |
| Memory, 10 tabs (private bytes) (MiB) | 1,081 [1,079–1,082] | 952 [951–956]<br>Δ -11.9%, p=0.008 **better** | 1,034 [1,031–1,036]<br>Δ -4.3%, p=0.008 **better** | 1,041 [1,033–1,042]<br>Δ -3.6%, p=0.008 **better** |
| Memory, 30 tabs (private bytes) (MiB) | 1,868 [1,868–1,870] | 1,612 [1,608–1,613]<br>Δ -13.7%, p=0.008 **better** | 1,826 [1,823–1,828]<br>Δ -2.3%, p=0.008 **better** | 1,380 [1,378–1,383]<br>Δ -26.1%, p=0.008 **better** |
| Memory, 30 s after closing tabs (private bytes) (MiB) | 745 [741–747] | 696 [675–706]<br>Δ -6.6%, p=0.008 **better** | 704 [704–707]<br>Δ -5.5%, p=0.008 **better** | 698 [695–698]<br>Δ -6.3%, p=0.008 **better** |
| Memory, Video playing (private bytes) (MiB) | 800 [796–802] | 728 [726–735]<br>Δ -9.1%, p=0.008 **better** | 761 [761–762]<br>Δ -4.9%, p=0.008 **better** | 755 [752–756]<br>Δ -5.6%, p=0.008 **better** |
| Memory, 8 real sites (private bytes) (MiB) | 2,497 [2,468–2,499] | 5,178 [4,876–5,413]<br>Δ +107.4%, p=0.008 **worse** | 2,449 [2,422–2,454]<br>Δ -1.9%, p=0.095 | 2,438 [2,437–2,447]<br>Δ -2.3%, p=0.008 **better** |
