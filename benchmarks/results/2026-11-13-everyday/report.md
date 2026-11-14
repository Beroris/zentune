# Benchmark: 2026-11-13-everyday

> **Note, added after the run:** the real-site scrolling rows scrolled chatgpt.com, the last site opened, not the first: Zen inserts each background tab next to the current one. The harness now scrolls the first site.

| | |
|---|---|
| Zen | 1.24.1b (Firefox 159.0.1, build 20261106124806) |
| OS | Windows-11-10.0.26200-SP0 |
| CPU | AMD Ryzen 5 5600X 6-Core Processor              (6 cores / 12 threads) |
| RAM | 15.9 GB |
| GPU | AMD Radeon RX 6800 XT (driver 32.0.21045.16010), compositor WebRender Layer Compositor |
| Display | 2560x1440 @ 300 Hz |
| Power plan | None |
| Extensions | baseline: none; ubo: uBlock Origin 1.76.0; ubo-trusted: uBlock Origin 1.76.0 |
| Workload | ZenTune offline workload v1, scenarios: realweb |
| Runs | 5 per configuration, interleaved; failed sessions: baseline 0, ubo 0, ubo-trusted 0 |
| Rendering check | sessions whose frames didn't match the monitor's refresh rate (their scrolling and paint timings are left out): baseline 0, ubo 0, ubo-trusted 0 |
| ZenTune | 0.1.0 |

Medians over runs, with the interquartile range in brackets. Δ is the change of the median against **baseline**; p is the exact two-sided Mann-Whitney U test. A result counts only when p < 0.05 and Δ is bigger than the metric's noise floor. Scroll-feel rows describe the motion and get no verdict.

The real-sites rows load live websites, so ads and page content differ from run to run, and they are noisier than the offline rows.

Real sites: the `everyday` set. Per-site rows count the processes Fission gave that site and the requests its tab made. A site's processes include its frames embedded in other sites' pages; frames from other sites (ads, video players, sign-in widgets) are under "other sites' processes".

**ubo**: extension `ublock_origin-1.76.0.xpi`
**ubo-trusted**: extension `ublock_origin-1.76.0.xpi`, the real sites trusted in uBlock Origin (it is off for them)

| Metric | baseline | ubo | ubo-trusted |
|---|---|---|---|
| Startup: first paint (ms) | 538 [537–575] | 568 [529–604]<br>Δ +5.6%, p=1.000 | 611 [520–667]<br>Δ +13.6%, p=1.000 |
| Startup: session restored (ms) | 595 [593–636] | 625 [589–693]<br>Δ +5.0%, p=0.841 | 677 [583–761]<br>Δ +13.8%, p=1.000 |
| Real sites: opening 8 at once, until all loaded (ms) | 3,351 [3,298–3,629] | 3,449 [3,335–4,304]<br>Δ +2.9%, p=1.000 | 4,252 [3,093–4,407]<br>Δ +26.9%, p=0.690 |
| Real sites: tabs still loading after 60 s (count) | 0 [0–0] | 0 [0–0]<br>Δ +0.0%, p=1.000 | 0 [0–0]<br>Δ +0.0%, p=1.000 |
| Real sites: network requests (count) | 700 [699–712] | 753 [737–764]<br>Δ +7.6%, p=0.008 **worse** | 736 [729–738]<br>Δ +5.1%, p=0.008 **worse** |
| Real sites: data downloaded (MB) | 4.47 [4.46–4.84] | 5.52 [4.45–5.69]<br>Δ +23.6%, p=0.690 | 4.63 [4.15–6.03]<br>Δ +3.7%, p=0.690 |
| Real sites: CPU with 8 sites open (1 foreground) (% core) | 24.05 [23.25–24.74] | 25.31 [22.96–29.34]<br>Δ +5.2%, p=0.841 | 28.42 [26.30–28.68]<br>Δ +18.2%, p=0.016 **worse** |
| Real sites: scrolling the first site, 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Real sites: scrolling the first site, frames over 1.5x vsync (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.09]<br>Δ +0.0%, p=0.722 | 0.26 [0.00–0.26]<br>Δ +inf%, p=0.167 |
| Memory, 8 real sites (working set) (MiB) | 2,100 [2,099–2,121] | 2,255 [2,251–2,277]<br>Δ +7.4%, p=0.008 **worse** | 2,353 [2,311–2,355]<br>Δ +12.1%, p=0.008 **worse** |
| Memory, 8 real sites (private working set) (MiB) | 1,175 [1,169–1,176] | 1,350 [1,340–1,371]<br>Δ +14.8%, p=0.008 **worse** | 1,390 [1,351–1,392]<br>Δ +18.3%, p=0.008 **worse** |
| Memory, 8 real sites (private bytes) (MiB) | 1,686 [1,666–1,694] | 1,847 [1,842–1,852]<br>Δ +9.6%, p=0.008 **worse** | 1,919 [1,911–1,935]<br>Δ +13.8%, p=0.008 **worse** |
| Real sites, wikipedia.org: memory (MiB) | 49.4 [49.0–49.7] | 50.9 [50.9–51.8]<br>Δ +3.0%, p=0.008 **worse** | 52.0 [51.5–52.1]<br>Δ +5.2%, p=0.008 **worse** |
| Real sites, wikipedia.org: CPU (% core) | 1.69 [1.68–1.71] | 1.70 [1.68–2.32]<br>Δ +0.4%, p=0.690 | 1.73 [1.71–1.80]<br>Δ +2.1%, p=0.310 |
| Real sites, wikipedia.org: network requests (tab and service worker) (count) | 28 [28–28] | 28 [28–28]<br>Δ +0.0%, p=1.000 | 28 [28–28]<br>Δ +0.0%, p=1.000 |
| Real sites, wikipedia.org: data downloaded (tab and service worker) (MB) | 0.12 [0.12–0.12] | 0.12 [0.12–0.12]<br>Δ -1.6%, p=0.008 | 0.12 [0.12–0.12]<br>Δ +0.0%, p=0.452 |
| Real sites, google.com: memory (MiB) | 57.5 [56.3–58.0] | 73.3 [71.7–73.8]<br>Δ +27.4%, p=0.008 **worse** | 69.7 [69.6–69.7]<br>Δ +21.1%, p=0.008 **worse** |
| Real sites, google.com: CPU (% core) | 0.03 [0.03–0.03] | 0.06 [0.05–0.06]<br>Δ +86.7%, p=0.008 **worse** | 0.03 [0.03–0.03]<br>Δ +6.7%, p=0.444 |
| Real sites, google.com: network requests (tab and service worker) (count) | 47 [46–48] | 58 [58–59]<br>Δ +23.4%, p=0.071 | 46 [46–47]<br>Δ -2.1%, p=0.468 |
| Real sites, google.com: data downloaded (tab and service worker) (MB) | 0.78 [0.78–0.79] | 0.80 [0.80–0.80]<br>Δ +2.0%, p=0.008 | 0.81 [0.81–0.82]<br>Δ +3.5%, p=0.008 |
| Real sites, youtube.com: memory (MiB) | 185 [184–199] | 220 [217–226]<br>Δ +18.8%, p=0.151 | 229 [199–244]<br>Δ +23.9%, p=0.151 |
| Real sites, youtube.com: CPU (% core) | 0.30 [0.28–0.36] | 0.47 [0.43–2.24]<br>Δ +54.4%, p=0.056 | 2.42 [1.78–2.88]<br>Δ +693.1%, p=0.016 **worse** |
| Real sites, youtube.com: network requests (tab and service worker) (count) | 85 [83–89] | 101 [91–113]<br>Δ +18.8%, p=0.238 | 104 [99–110]<br>Δ +22.4%, p=0.056 |
| Real sites, youtube.com: data downloaded (tab and service worker) (MB) | 2.63 [1.93–2.64] | 3.04 [2.64–3.69]<br>Δ +15.4%, p=0.151 | 2.77 [2.28–3.00]<br>Δ +5.5%, p=0.222 |
| Real sites, perplexity.ai: memory (MiB) | 273 [270–276] | 298 [289–304]<br>Δ +9.2%, p=0.016 **worse** | 293 [290–297]<br>Δ +7.0%, p=0.008 **worse** |
| Real sites, perplexity.ai: CPU (% core) | 0.68 [0.68–0.69] | 0.34 [0.34–0.42]<br>Δ -49.3%, p=0.008 **better** | 0.72 [0.69–0.76]<br>Δ +5.9%, p=0.310 |
| Real sites, perplexity.ai: network requests (tab and service worker) (count) | 179 [176–179] | 183 [181–183]<br>Δ +2.2%, p=0.024 | 177 [176–177]<br>Δ -1.1%, p=0.508 |
| Real sites, perplexity.ai: data downloaded (tab and service worker) (MB) | 0.69 [0.67–0.69] | 0.67 [0.67–0.67]<br>Δ -3.3%, p=0.151 | 0.69 [0.68–0.69]<br>Δ -0.8%, p=1.000 |
| Real sites, copilot.com: memory (MiB) | 44.4 [44.3–44.5] | 51.5 [51.0–51.7]<br>Δ +16.0%, p=0.008 **worse** | 51.4 [51.3–52.8]<br>Δ +15.7%, p=0.008 **worse** |
| Real sites, copilot.com: CPU (% core) | 0.04 [0.04–0.05] | 0.06 [0.06–0.07]<br>Δ +37.8%, p=0.008 **worse** | 0.06 [0.06–0.06]<br>Δ +33.3%, p=0.008 **worse** |
| Real sites, copilot.com: network requests (tab and service worker) (count) | 53 [53–53] | 71 [71–71]<br>Δ +34.0%, p=0.008 **worse** | 71 [71–71]<br>Δ +34.0%, p=0.008 **worse** |
| Real sites, copilot.com: data downloaded (tab and service worker) (MB) | 0.08 [0.08–0.08] | 0.07 [0.07–0.07]<br>Δ -5.4%, p=0.008 **better** | 0.07 [0.07–0.07]<br>Δ -5.4%, p=0.008 **better** |
| Real sites, localhost: memory (MiB) | 26.1 [26.1–26.2] | 29.4 [29.4–29.4]<br>Δ +12.7%, p=0.008 **worse** | 28.4 [28.4–28.6]<br>Δ +9.0%, p=0.008 **worse** |
| Real sites, localhost: CPU (% core) | 0.13 [0.12–0.14] | 0.16 [0.16–0.18]<br>Δ +26.0%, p=0.016 **worse** | 0.12 [0.12–0.13]<br>Δ -1.6%, p=0.579 |
| Real sites, localhost: network requests (tab and service worker) (count) | 3 [3–3] | 3 [3–3]<br>Δ +0.0%, p=1.000 | 3 [3–3]<br>Δ +0.0%, p=1.000 |
| Real sites, localhost: data downloaded (tab and service worker) (MB) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| Real sites, chatgpt.com: memory (MiB) | 85.2 [83.2–88.8] | 85.7 [85.1–86.2]<br>Δ +0.6%, p=0.841 | 87.2 [86.4–87.9]<br>Δ +2.3%, p=0.690 |
| Real sites, chatgpt.com: CPU (% core) | 0.03 [0.03–0.03] | 0.03 [0.03–0.04]<br>Δ +6.9%, p=0.548 | 0.03 [0.03–0.03]<br>Δ +6.9%, p=0.968 |
| Real sites, chatgpt.com: network requests (tab and service worker) (count) | 299 [299–299] | 303 [303–303]<br>Δ +1.3%, p=0.008 | 300 [300–300]<br>Δ +0.3%, p=0.008 |
| Real sites, chatgpt.com: data downloaded (tab and service worker) (MB) | 0.00 [0.00–1.07] | 0.00 [0.00–0.00]<br>Δ -51.1%, p=0.087 | 0.00 [0.00–1.07]<br>Δ +0.1%, p=0.651 |
| Real sites, other sites' processes (embedded frames): memory (MiB) | 16.2 [15.9–16.2] | 0.0 [0.0–0.0]<br>Δ -100.0%, p=0.008 **better** | 24.4 [21.1–24.8]<br>Δ +50.8%, p=0.008 **worse** |
| Real sites, other sites' processes (embedded frames): CPU (% core) | 0.02 [0.02–0.02] | 0.00 [0.00–0.00]<br>Δ -100.0%, p=0.008 **better** | 0.02 [0.02–0.02]<br>Δ +22.2%, p=0.079 |
