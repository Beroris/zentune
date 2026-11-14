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
| Extensions | baseline: none; ubo: uBlock Origin 1.76.0; balanced-ubo: uBlock Origin 1.76.0; lightweight-ubo: uBlock Origin 1.76.0 |
| Workload | ZenTune offline workload v1, scenarios: startup, idle, tabs, switch, close, newtab, scroll, video, realweb |
| Runs | 5 per configuration, interleaved; failed sessions: baseline 0, ubo 0, balanced-ubo 0, lightweight-ubo 0 |
| Rendering check | sessions whose frames didn't match the monitor's refresh rate (their scrolling and paint timings are left out): baseline 0, ubo 0, balanced-ubo 0, lightweight-ubo 0 |
| ZenTune | 0.1.0 |

Medians over runs, with the interquartile range in brackets. Δ is the change of the median against **baseline**; p is the exact two-sided Mann-Whitney U test. A result counts only when p < 0.05 and Δ is bigger than the metric's noise floor. Scroll-feel rows describe the motion and get no verdict.

The real-sites rows load live websites, so ads and page content differ from run to run, and they are noisier than the offline rows.

**ubo**: extension `ublock_origin-1.76.0.xpi`
**balanced-ubo**: `dom.ipc.processPrelaunch.fission.number=1`, extension `ublock_origin-1.76.0.xpi`
**lightweight-ubo**: `dom.ipc.processPrelaunch.fission.number=1`, `dom.ipc.processCount.webIsolated=1`, extension `ublock_origin-1.76.0.xpi`

| Metric | baseline | ubo | balanced-ubo | lightweight-ubo |
|---|---|---|---|---|
| Startup: first paint (ms) | 524 [515–540] | 521 [519–531]<br>Δ -0.6%, p=0.841 | 534 [530–542]<br>Δ +2.0%, p=0.333 | 528 [528–532]<br>Δ +0.9%, p=0.421 |
| Startup: session restored (ms) | 580 [572–592] | 578 [578–590]<br>Δ -0.3%, p=0.802 | 594 [588–600]<br>Δ +2.4%, p=0.151 | 587 [586–588]<br>Δ +1.2%, p=0.421 |
| Idle CPU (1 tab) (% core) | 0.27 [0.26–0.27] | 0.27 [0.26–0.28]<br>Δ +3.0%, p=0.548 | 0.27 [0.26–0.28]<br>Δ +1.5%, p=0.548 | 0.26 [0.26–0.27]<br>Δ -2.3%, p=0.841 |
| CPU with 10 tabs (1 foreground) (% core) | 0.50 [0.48–0.51] | 0.71 [0.71–0.71]<br>Δ +41.1%, p=0.008 **worse** | 0.71 [0.70–0.71]<br>Δ +40.3%, p=0.008 **worse** | 0.71 [0.70–0.71]<br>Δ +40.1%, p=0.008 **worse** |
| Processes with 10 tabs (count) | 21 [21–21] | 21 [21–21]<br>Δ +0.0%, p=1.000 | 19 [19–19]<br>Δ -9.5%, p=0.008 **better** | 19 [19–19]<br>Δ -9.5%, p=0.008 **better** |
| Opening background tabs up to 10: until all loaded (ms) | 298 [297–303] | 592 [588–597]<br>Δ +98.9%, p=0.016 **worse** | 610 [499–614]<br>Δ +105.0%, p=0.032 **worse** | 608 [608–612]<br>Δ +104.5%, p=0.008 **worse** |
| CPU with 30 tabs (1 foreground) (% core) | 1.87 [1.83–1.89] | 2.49 [2.48–2.51]<br>Δ +33.2%, p=0.008 **worse** | 2.46 [2.46–2.49]<br>Δ +31.5%, p=0.008 **worse** | 2.28 [2.28–2.30]<br>Δ +21.9%, p=0.008 **worse** |
| Processes with 30 tabs (count) | 41 [41–41] | 41 [41–41]<br>Δ +0.0%, p=1.000 | 39 [39–39]<br>Δ -4.9%, p=0.008 **better** | 19 [19–19]<br>Δ -53.7%, p=0.008 **better** |
| Opening background tabs up to 30: until all loaded (ms) | 767 [761–781] | 921 [918–922]<br>Δ +20.1%, p=0.008 **worse** | 957 [955–960]<br>Δ +24.8%, p=0.008 **worse** | 603 [595–616]<br>Δ -21.4%, p=0.008 **better** |
| Tab switch to the oldest background tab: layers ready, median (ms) | 6.8 [6.7–6.8] | 7.1 [7.1–7.1]<br>Δ +4.0%, p=0.008 | 7.2 [7.0–7.3]<br>Δ +6.2%, p=0.008 **worse** | 7.1 [7.0–7.2]<br>Δ +4.0%, p=0.016 |
| Tab switch to the oldest background tab: painted, median (ms) | 11.0 [10.8–11.4] | 11.6 [11.5–11.6]<br>Δ +5.4%, p=0.056 | 11.6 [11.2–11.7]<br>Δ +5.5%, p=0.310 | 10.8 [10.8–11.3]<br>Δ -2.0%, p=0.690 |
| Tab switch to the oldest background tab: layers ready, 90th percentile (ms) | 9.0 [9.0–9.1] | 9.6 [9.4–9.8]<br>Δ +6.3%, p=0.016 **worse** | 9.7 [9.6–9.7]<br>Δ +6.8%, p=0.008 **worse** | 9.3 [9.1–9.6]<br>Δ +2.3%, p=0.222 |
| Tab switch between recent tabs: layers ready, median (ms) | 5.7 [5.7–5.8] | 5.8 [5.8–5.9]<br>Δ +1.3%, p=0.222 | 5.8 [5.6–5.9]<br>Δ +1.5%, p=0.690 | 5.9 [5.8–5.9]<br>Δ +3.1%, p=0.032 |
| Tab switch between recent tabs: painted, median (ms) | 8.0 [8.0–8.1] | 9.4 [9.3–10.1]<br>Δ +17.5%, p=0.095 | 8.2 [8.0–8.3]<br>Δ +2.3%, p=0.690 | 9.4 [9.1–9.5]<br>Δ +16.8%, p=0.151 |
| Tab switch between recent tabs: layers ready, 90th percentile (ms) | 6.6 [6.0–6.8] | 6.5 [6.5–6.6]<br>Δ -1.4%, p=1.000 | 6.3 [6.3–6.4]<br>Δ -4.2%, p=1.000 | 6.7 [6.4–6.8]<br>Δ +0.8%, p=0.690 |
| Tab switches that had to reload (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| New tab on a new site, until loaded (ms) | 47.2 [45.8–48.1] | 55.9 [55.4–56.2]<br>Δ +18.5%, p=0.008 **worse** | 54.3 [53.5–54.3]<br>Δ +15.1%, p=0.008 **worse** | 55.4 [55.4–55.8]<br>Δ +17.3%, p=0.008 **worse** |
| Scrolling: 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Scrolling: frames over 1.5x vsync (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| Scrolling CPU (% core) | 8.61 [8.25–8.77] | 8.67 [8.45–8.73]<br>Δ +0.7%, p=0.841 | 8.64 [8.60–8.67]<br>Δ +0.3%, p=1.000 | 8.68 [8.66–8.70]<br>Δ +0.7%, p=0.421 |
| Video playback CPU (% core) | 12.68 [12.55–12.80] | 12.74 [12.73–12.76]<br>Δ +0.6%, p=0.841 | 12.90 [12.85–12.93]<br>Δ +1.8%, p=0.095 | 12.82 [12.80–12.91]<br>Δ +1.1%, p=0.175 |
| Video dropped frames (%) | 0.18 [0.18–0.18] | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 |
| Real sites: opening 8 at once, until all loaded (ms) | 5,035 [4,342–5,805] | 4,206 [4,112–4,217]<br>Δ -16.5%, p=0.032 **better** | 4,202 [4,074–4,234]<br>Δ -16.6%, p=0.032 **better** | 4,213 [4,060–4,221]<br>Δ -16.3%, p=0.008 **better** |
| Real sites: tabs still loading after 60 s (count) | 0 [0–0] | 0 [0–0]<br>Δ +0.0%, p=1.000 | 0 [0–0]<br>Δ +0.0%, p=1.000 | 0 [0–0]<br>Δ +0.0%, p=1.000 |
| Real sites: network requests (count) | 4484 [3626–4646] | 1224 [1221–1229]<br>Δ -72.7%, p=0.008 **better** | 1219 [1218–1219]<br>Δ -72.8%, p=0.008 **better** | 1222 [1218–1222]<br>Δ -72.7%, p=0.008 **better** |
| Real sites: data downloaded (MB) | 24.09 [20.93–28.55] | 4.69 [4.03–9.34]<br>Δ -80.5%, p=0.008 **better** | 9.30 [4.08–9.35]<br>Δ -61.4%, p=0.008 **better** | 4.75 [4.23–9.33]<br>Δ -80.3%, p=0.008 **better** |
| Real sites: CPU with 8 sites open (1 foreground) (% core) | 127.74 [104.88–129.56] | 53.16 [52.95–53.66]<br>Δ -58.4%, p=0.008 **better** | 53.04 [52.92–53.85]<br>Δ -58.5%, p=0.008 **better** | 53.45 [52.97–53.52]<br>Δ -58.2%, p=0.008 **better** |
| Real sites: scrolling a news page, 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Real sites: scrolling a news page, frames over 1.5x vsync (%) | 0.26 [0.26–0.43] | 0.00 [0.00–0.00]<br>Δ -100.0%, p=0.008 **better** | 0.00 [0.00–0.00]<br>Δ -100.0%, p=0.008 **better** | 0.00 [0.00–0.00]<br>Δ -100.0%, p=0.008 **better** |
| Memory, Idle (working set) (MiB) | 743 [743–744] | 813 [811–815]<br>Δ +9.4%, p=0.008 **worse** | 741 [717–742]<br>Δ -0.3%, p=0.056 | 739 [738–739]<br>Δ -0.6%, p=0.008 |
| Memory, 10 tabs (working set) (MiB) | 1,364 [1,363–1,370] | 1,521 [1,519–1,524]<br>Δ +11.5%, p=0.008 **worse** | 1,436 [1,423–1,444]<br>Δ +5.3%, p=0.008 **worse** | 1,451 [1,447–1,451]<br>Δ +6.4%, p=0.008 **worse** |
| Memory, 30 tabs (working set) (MiB) | 2,478 [2,468–2,565] | 2,785 [2,780–2,786]<br>Δ +12.4%, p=0.008 **worse** | 2,717 [2,715–2,813]<br>Δ +9.6%, p=0.008 **worse** | 1,606 [1,598–1,705]<br>Δ -35.2%, p=0.008 **better** |
| Memory, 30 s after closing tabs (working set) (MiB) | 634 [630–798] | 650 [639–652]<br>Δ +2.5%, p=0.421 | 571 [570–803]<br>Δ -10.0%, p=0.690 | 565 [565–801]<br>Δ -10.8%, p=0.690 |
| Memory, Video playing (working set) (MiB) | 746 [735–963] | 768 [764–781]<br>Δ +3.0%, p=0.421 | 698 [690–970]<br>Δ -6.3%, p=0.690 | 704 [689–971]<br>Δ -5.5%, p=0.690 |
| Memory, 8 real sites (working set) (MiB) | 6,027 [5,876–6,184] | 2,881 [2,855–2,902]<br>Δ -52.2%, p=0.008 **better** | 2,792 [2,786–3,064]<br>Δ -53.7%, p=0.008 **better** | 2,831 [2,791–3,097]<br>Δ -53.0%, p=0.008 **better** |
| Memory, Idle (private working set) (MiB) | 317 [317–318] | 377 [375–378]<br>Δ +18.8%, p=0.008 **worse** | 358 [311–360]<br>Δ +12.7%, p=0.690 | 357 [357–357]<br>Δ +12.5%, p=0.008 **worse** |
| Memory, 10 tabs (private working set) (MiB) | 522 [521–526] | 636 [635–639]<br>Δ +21.8%, p=0.008 **worse** | 606 [588–611]<br>Δ +16.1%, p=0.008 **worse** | 620 [617–620]<br>Δ +18.8%, p=0.008 **worse** |
| Memory, 30 tabs (private working set) (MiB) | 873 [871–920] | 1,074 [1,061–1,078]<br>Δ +23.0%, p=0.008 **worse** | 1,062 [1,049–1,115]<br>Δ +21.6%, p=0.008 **worse** | 786 [781–851]<br>Δ -9.9%, p=0.008 **better** |
| Memory, 30 s after closing tabs (private working set) (MiB) | 270 [270–355] | 271 [266–276]<br>Δ +0.3%, p=0.841 | 250 [249–405]<br>Δ -7.6%, p=0.690 | 247 [247–403]<br>Δ -8.6%, p=0.690 |
| Memory, Video playing (private working set) (MiB) | 286 [285–382] | 315 [310–315]<br>Δ +10.2%, p=0.421 | 294 [289–434]<br>Δ +2.9%, p=0.222 | 295 [292–435]<br>Δ +3.2%, p=0.222 |
| Memory, 8 real sites (private working set) (MiB) | 3,308 [3,249–3,436] | 1,658 [1,640–1,664]<br>Δ -49.9%, p=0.008 **better** | 1,631 [1,626–1,732]<br>Δ -50.7%, p=0.008 **better** | 1,655 [1,631–1,769]<br>Δ -50.0%, p=0.008 **better** |
| Memory, Idle (private bytes) (MiB) | 576 [557–576] | 636 [636–641]<br>Δ +10.5%, p=0.008 **worse** | 597 [595–602]<br>Δ +3.7%, p=0.008 **worse** | 595 [578–599]<br>Δ +3.3%, p=0.008 **worse** |
| Memory, 10 tabs (private bytes) (MiB) | 952 [951–956] | 1,081 [1,079–1,082]<br>Δ +13.5%, p=0.008 **worse** | 1,034 [1,031–1,036]<br>Δ +8.6%, p=0.008 **worse** | 1,041 [1,033–1,042]<br>Δ +9.4%, p=0.008 **worse** |
| Memory, 30 tabs (private bytes) (MiB) | 1,612 [1,608–1,613] | 1,868 [1,868–1,870]<br>Δ +15.9%, p=0.008 **worse** | 1,826 [1,823–1,828]<br>Δ +13.3%, p=0.008 **worse** | 1,380 [1,378–1,383]<br>Δ -14.4%, p=0.008 **better** |
| Memory, 30 s after closing tabs (private bytes) (MiB) | 696 [675–706] | 745 [741–747]<br>Δ +7.1%, p=0.008 **worse** | 704 [704–707]<br>Δ +1.2%, p=0.310 | 698 [695–698]<br>Δ +0.3%, p=1.000 |
| Memory, Video playing (private bytes) (MiB) | 728 [726–735] | 800 [796–802]<br>Δ +10.0%, p=0.008 **worse** | 761 [761–762]<br>Δ +4.6%, p=0.008 **worse** | 755 [752–756]<br>Δ +3.8%, p=0.008 **worse** |
| Memory, 8 real sites (private bytes) (MiB) | 5,178 [4,876–5,413] | 2,497 [2,468–2,499]<br>Δ -51.8%, p=0.008 **better** | 2,449 [2,422–2,454]<br>Δ -52.7%, p=0.008 **better** | 2,438 [2,437–2,447]<br>Δ -52.9%, p=0.008 **better** |
