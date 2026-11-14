# Benchmark: 2026-11-13-presets

> **Note, added after the run:** the configuration called `performance` here was a candidate (6 spare processes). It wasn't clearly faster and cost memory, so it was rejected, and the released Performance preset sets nothing. Balanced and Lightweight are as released.

| | |
|---|---|
| Zen | 1.24.1b (Firefox 159.0.1, build 20261106124806) |
| OS | Windows-11-10.0.26200-SP0 |
| CPU | AMD Ryzen 5 5600X 6-Core Processor              (6 cores / 12 threads) |
| RAM | 15.9 GB |
| GPU | AMD Radeon RX 6800 XT (driver 32.0.21045.16010), compositor WebRender Layer Compositor |
| Display | 2560x1440 @ 300 Hz |
| Power plan | None |
| Extensions | none |
| Workload | ZenTune offline workload v1, scenarios: startup, idle, tabs, switch, close, newtab, scroll, video |
| Runs | 5 per configuration, interleaved; failed sessions: baseline 0, balanced 0, lightweight 0, performance 0 |
| Rendering check | sessions whose frames didn't match the monitor's refresh rate (their scrolling and paint timings are left out): baseline 0, balanced 0, lightweight 0, performance 0 |
| ZenTune | 0.1.0 |

Medians over runs, with the interquartile range in brackets. Δ is the change of the median against baseline; p is the exact two-sided Mann-Whitney U test. A result counts only when p < 0.05 and Δ is bigger than the metric's noise floor.

**balanced**: `dom.ipc.processPrelaunch.fission.number=1`
**lightweight**: `dom.ipc.processPrelaunch.fission.number=1`, `dom.ipc.processCount.webIsolated=1`
**performance**: `dom.ipc.processPrelaunch.fission.number=6`

| Metric | baseline | balanced | lightweight | performance |
|---|---|---|---|---|
| Startup: first paint (ms) | 534 [534–538] | 540 [540–544]<br>Δ +1.0%, p=0.032 | 543 [536–543]<br>Δ +1.6%, p=0.278 | 534 [534–538]<br>Δ -0.1%, p=0.810 |
| Startup: session restored (ms) | 597 [594–597] | 604 [599–604]<br>Δ +1.1%, p=0.016 | 602 [596–602]<br>Δ +0.9%, p=0.286 | 593 [593–596]<br>Δ -0.7%, p=0.532 |
| Idle CPU (1 tab) (% core) | 0.28 [0.28–0.29] | 0.28 [0.28–0.28]<br>Δ -2.1%, p=0.262 | 0.29 [0.28–0.29]<br>Δ +0.7%, p=1.000 | 0.29 [0.28–0.30]<br>Δ +1.4%, p=0.460 |
| CPU with 10 tabs (1 foreground) (% core) | 0.49 [0.46–0.50] | 0.48 [0.47–0.50]<br>Δ -2.2%, p=0.984 | 0.49 [0.47–0.49]<br>Δ -1.4%, p=0.690 | 0.47 [0.47–0.48]<br>Δ -4.7%, p=0.500 |
| Processes with 10 tabs (count) | 21 [21–21] | 19 [19–19]<br>Δ -9.5%, p=0.008 **better** | 19 [19–19]<br>Δ -9.5%, p=0.008 **better** | 24 [24–24]<br>Δ +14.3%, p=0.008 **worse** |
| Opening background tabs up to 10: until all loaded (ms) | 288 [283–294] | 305 [299–306]<br>Δ +6.0%, p=0.151 | 308 [305–313]<br>Δ +6.9%, p=0.151 | 269 [266–283]<br>Δ -6.7%, p=0.151 |
| CPU with 30 tabs (1 foreground) (% core) | 1.71 [1.70–1.72] | 1.74 [1.73–1.74]<br>Δ +1.6%, p=0.421 | 1.49 [1.49–1.51]<br>Δ -13.0%, p=0.008 **better** | 1.73 [1.72–1.77]<br>Δ +0.8%, p=0.151 |
| Processes with 30 tabs (count) | 41 [41–41] | 39 [39–39]<br>Δ -4.9%, p=0.008 **better** | 19 [19–19]<br>Δ -53.7%, p=0.008 **better** | 44 [44–44]<br>Δ +7.3%, p=0.008 **worse** |
| Opening background tabs up to 30: until all loaded (ms) | 753 [753–765] | 767 [767–775]<br>Δ +1.8%, p=0.095 | 566 [563–573]<br>Δ -24.9%, p=0.008 **better** | 734 [733–738]<br>Δ -2.5%, p=0.032 |
| Tab switch to the oldest background tab: layers ready, median (ms) | 7.3 [7.1–7.3] | 7.1 [7.1–7.3]<br>Δ -1.6%, p=0.548 | 6.8 [6.8–6.9]<br>Δ -5.6%, p=0.008 **better** | 7.1 [7.1–7.2]<br>Δ -2.0%, p=0.310 |
| Tab switch to the oldest background tab: painted, median (ms) | 11.4 [11.2–11.6] | 11.4 [11.2–11.4]<br>Δ +0.3%, p=1.000 | 11.2 [10.9–11.3]<br>Δ -1.7%, p=0.548 | 11.0 [10.9–11.6]<br>Δ -3.1%, p=0.690 |
| Tab switch to the oldest background tab: layers ready, 90th percentile (ms) | 9.8 [9.8–9.9] | 9.5 [9.4–9.5]<br>Δ -2.9%, p=0.151 | 8.7 [8.6–8.7]<br>Δ -11.1%, p=0.008 **better** | 9.5 [9.3–10.0]<br>Δ -2.5%, p=1.000 |
| Tab switch between recent tabs: layers ready, median (ms) | 5.9 [5.9–5.9] | 5.8 [5.8–5.9]<br>Δ -0.8%, p=0.151 | 5.7 [5.7–5.7]<br>Δ -2.7%, p=0.008 | 5.9 [5.8–5.9]<br>Δ +0.4%, p=1.000 |
| Tab switch between recent tabs: painted, median (ms) | 10.0 [9.9–10.2] | 9.9 [9.8–10.0]<br>Δ -1.3%, p=0.222 | 9.3 [9.2–10.0]<br>Δ -7.5%, p=0.310 | 9.9 [9.8–9.9]<br>Δ -1.5%, p=0.310 |
| Tab switch between recent tabs: layers ready, 90th percentile (ms) | 6.3 [6.2–6.3] | 6.4 [6.3–6.4]<br>Δ +0.5%, p=0.690 | 6.5 [6.3–6.7]<br>Δ +2.2%, p=0.690 | 6.3 [6.3–6.3]<br>Δ -0.2%, p=0.841 |
| Tab switches that had to reload (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| New tab on a new site, until loaded (ms) | 44.7 [44.3–45.4] | 45.7 [45.7–46.0]<br>Δ +2.3%, p=0.032 | 45.0 [45.0–45.4]<br>Δ +0.7%, p=0.421 | 45.0 [44.5–45.3]<br>Δ +0.7%, p=0.841 |
| Scrolling: 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Scrolling: frames over 1.5x vsync (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| Scrolling CPU (% core) | 7.97 [7.94–8.03] | 8.12 [7.99–8.13]<br>Δ +1.9%, p=0.278 | 8.15 [8.11–8.18]<br>Δ +2.3%, p=0.151 | 8.16 [8.10–8.19]<br>Δ +2.5%, p=0.135 |
| Video playback CPU (% core) | 12.95 [12.95–12.95] | 13.10 [12.97–13.14]<br>Δ +1.2%, p=0.151 | 13.11 [13.05–13.15]<br>Δ +1.2%, p=0.095 | 13.08 [13.01–13.16]<br>Δ +1.0%, p=0.151 |
| Video dropped frames (%) | 0.17 [0.17–0.17] | 0.17 [0.17–0.17]<br>Δ +0.0%, p=1.000 | 0.17 [0.17–0.17]<br>Δ +0.0%, p=1.000 | 0.17 [0.17–0.17]<br>Δ +0.0%, p=1.000 |
| Memory, Idle (working set) (MiB) | 744 [744–746] | 672 [671–672]<br>Δ -9.7%, p=0.008 **better** | 672 [671–672]<br>Δ -9.7%, p=0.008 **better** | 852 [851–852]<br>Δ +14.4%, p=0.008 **worse** |
| Memory, 10 tabs (working set) (MiB) | 1,363 [1,362–1,364] | 1,293 [1,292–1,293]<br>Δ -5.1%, p=0.008 **better** | 1,291 [1,289–1,292]<br>Δ -5.3%, p=0.008 **better** | 1,469 [1,468–1,470]<br>Δ +7.7%, p=0.008 **worse** |
| Memory, 30 tabs (working set) (MiB) | 2,477 [2,461–2,481] | 2,414 [2,412–2,417]<br>Δ -2.5%, p=0.095 | 1,407 [1,405–1,407]<br>Δ -43.2%, p=0.008 **better** | 2,564 [2,554–2,569]<br>Δ +3.5%, p=0.032 **worse** |
| Memory, 30 s after closing tabs (working set) (MiB) | 605 [602–621] | 526 [525–537]<br>Δ -13.1%, p=0.095 | 517 [516–521]<br>Δ -14.6%, p=0.008 **better** | 711 [710–715]<br>Δ +17.4%, p=0.151 |
| Memory, Video playing (working set) (MiB) | 730 [728–744] | 645 [645–661]<br>Δ -11.6%, p=0.095 | 635 [634–638]<br>Δ -13.0%, p=0.008 **better** | 835 [827–837]<br>Δ +14.3%, p=0.151 |
| Memory, Idle (private working set) (MiB) | 316 [315–318] | 299 [298–299]<br>Δ -5.5%, p=0.008 **better** | 298 [298–298]<br>Δ -5.7%, p=0.008 **better** | 342 [341–342]<br>Δ +8.2%, p=0.008 **worse** |
| Memory, 10 tabs (private working set) (MiB) | 519 [518–520] | 503 [503–504]<br>Δ -2.9%, p=0.008 **better** | 502 [500–502]<br>Δ -3.2%, p=0.008 **better** | 543 [542–544]<br>Δ +4.7%, p=0.008 **worse** |
| Memory, 30 tabs (private working set) (MiB) | 874 [866–880] | 862 [845–863]<br>Δ -1.3%, p=0.095 | 639 [638–639]<br>Δ -26.9%, p=0.008 **better** | 885 [881–886]<br>Δ +1.3%, p=0.222 |
| Memory, 30 s after closing tabs (private working set) (MiB) | 241 [239–252] | 223 [219–223]<br>Δ -7.7%, p=0.095 | 212 [212–215]<br>Δ -12.0%, p=0.008 **better** | 267 [264–269]<br>Δ +10.8%, p=0.151 |
| Memory, Video playing (private working set) (MiB) | 284 [283–295] | 263 [262–265]<br>Δ -7.4%, p=0.095 | 251 [250–255]<br>Δ -11.6%, p=0.008 **better** | 307 [307–309]<br>Δ +8.2%, p=0.151 |
| Memory, Idle (private bytes) (MiB) | 571 [568–571] | 533 [533–534]<br>Δ -6.5%, p=0.008 **better** | 532 [532–536]<br>Δ -6.7%, p=0.008 **better** | 626 [610–627]<br>Δ +9.7%, p=0.008 **worse** |
| Memory, 10 tabs (private bytes) (MiB) | 948 [948–951] | 914 [913–914]<br>Δ -3.6%, p=0.008 **better** | 914 [911–914]<br>Δ -3.6%, p=0.008 **better** | 1,004 [1,003–1,009]<br>Δ +5.9%, p=0.008 **worse** |
| Memory, 30 tabs (private bytes) (MiB) | 1,608 [1,604–1,608] | 1,570 [1,568–1,570]<br>Δ -2.4%, p=0.008 **better** | 1,204 [1,203–1,205]<br>Δ -25.1%, p=0.008 **better** | 1,663 [1,662–1,665]<br>Δ +3.4%, p=0.008 **worse** |
| Memory, 30 s after closing tabs (private bytes) (MiB) | 668 [668–669] | 630 [629–633]<br>Δ -5.7%, p=0.008 **better** | 625 [624–628]<br>Δ -6.5%, p=0.008 **better** | 726 [725–726]<br>Δ +8.6%, p=0.008 **worse** |
| Memory, Video playing (private bytes) (MiB) | 722 [719–725] | 682 [677–688]<br>Δ -5.4%, p=0.008 **better** | 676 [672–679]<br>Δ -6.3%, p=0.008 **better** | 778 [776–779]<br>Δ +7.9%, p=0.008 **worse** |
