# Benchmark: 2026-11-13-scrolling

| | |
|---|---|
| Zen | 1.24.1b (Firefox 159.0.1, build 20261106124806) |
| OS | Windows-11-10.0.26200-SP0 |
| CPU | AMD Ryzen 5 5600X 6-Core Processor              (6 cores / 12 threads) |
| RAM | 15.9 GB |
| GPU | AMD Radeon RX 6800 XT (driver 32.0.21045.16010), compositor WebRender Layer Compositor |
| Display | 2560x1440 @ 300 Hz |
| Power plan | None |
| Extensions | none (as seen in the first session) |
| Workload | ZenTune offline workload v1, scenarios: scroll, scrollfeel, scrollstress, video |
| Runs | 5 per configuration, interleaved; failed sessions: baseline 0, sharp 0, instant 0, natural 0, firefox 0, flat 0 |
| Rendering check | sessions whose frames didn't match the monitor's refresh rate (their scrolling and paint timings are left out): baseline 0, sharp 0, instant 0, natural 0, firefox 0, flat 0 |
| ZenTune | 0.1.0 |

Medians over runs, with the interquartile range in brackets. Δ is the change of the median against **baseline**; p is the exact two-sided Mann-Whitney U test. A result counts only when p < 0.05 and Δ is bigger than the metric's noise floor. Scroll-feel rows describe the motion and get no verdict.

**sharp**: `general.smoothScroll.msdPhysics.enabled=false`
**instant**: `general.smoothScroll.msdPhysics.enabled=false`, `mousewheel.default.delta_multiplier_y=275`
**natural**: `general.smoothScroll.msdPhysics.slowdownMinDeltaRatio="2"`, `general.smoothScroll.currentVelocityWeighting="1"`, `general.smoothScroll.stopDecelerationWeighting="1"`, `mousewheel.default.delta_multiplier_y=300`
**firefox**: `general.smoothScroll.msdPhysics.enabled=false`, `general.smoothScroll.currentVelocityWeighting="0.25"`, `general.smoothScroll.stopDecelerationWeighting="0.4"`, `general.smoothScroll.mouseWheel.durationMinMS=50`, `mousewheel.min_line_scroll_amount=5`, `mousewheel.default.delta_multiplier_y=100`
**flat**: `zen.theme.content-element-separation=0`, `zen.theme.border-radius=0`

| Metric | baseline | sharp | instant | natural | firefox | flat |
|---|---|---|---|---|---|---|
| Startup: first paint (ms) | 598 [591–627] | 607 [569–607]<br>Δ +1.5%, p=0.802 | 613 [612–651]<br>Δ +2.5%, p=0.548 | 594 [563–605]<br>Δ -0.7%, p=0.421 | 615 [608–625]<br>Δ +2.8%, p=0.841 | 588 [561–915]<br>Δ -1.7%, p=0.841 |
| Startup: session restored (ms) | 671 [647–688] | 664 [631–664]<br>Δ -1.0%, p=0.524 | 671 [670–720]<br>Δ +0.0%, p=0.730 | 649 [618–664]<br>Δ -3.3%, p=0.310 | 673 [666–683]<br>Δ +0.3%, p=1.000 | 646 [615–987]<br>Δ -3.7%, p=0.841 |
| Scrolling: 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Scrolling: frames over 1.5x vsync (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.16]<br>Δ +0.0%, p=0.444 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 |
| Scrolling CPU (% core) | 8.20 [7.93–8.81] | 7.83 [7.79–9.30]<br>Δ -4.5%, p=0.548 | 8.96 [8.41–9.06]<br>Δ +9.2%, p=0.310 | 8.63 [8.54–8.87]<br>Δ +5.3%, p=0.310 | 7.50 [7.47–7.51]<br>Δ -8.6%, p=0.056 | 8.15 [7.86–8.25]<br>Δ -0.6%, p=0.421 |
| Scrolling under load: 95th percentile frame time (ms) | 3.3 [3.3–3.3] | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 | 3.3 [3.3–3.3]<br>Δ +0.0%, p=1.000 |
| Scrolling under load: frames over 1.5x vsync (%) | 0.00 [0.00–0.00] | 0.09 [0.00–0.09]<br>Δ +inf%, p=0.405 | 0.00 [0.00–0.00]<br>Δ +0.0%, p=1.000 | 0.00 [0.00–0.09]<br>Δ +0.0%, p=0.444 | 0.00 [0.00–0.09]<br>Δ +0.0%, p=0.444 | 0.00 [0.00–0.09]<br>Δ +0.0%, p=0.722 |
| Scrolling under load: Zen CPU (% core) | 10.74 [10.23–14.68] | 14.89 [14.32–15.68]<br>Δ +38.6%, p=0.151 | 14.67 [14.60–15.21]<br>Δ +36.5%, p=0.421 | 14.70 [14.56–15.58]<br>Δ +36.8%, p=0.222 | 13.48 [13.42–13.92]<br>Δ +25.4%, p=0.548 | 11.93 [10.13–14.28]<br>Δ +11.1%, p=0.841 |
| Scroll feel: distance of one wheel notch (px) | 102 [102–102] | 102 [102–102]<br>Δ +0.0%, p=1.000 | 140 [140–140]<br>Δ +37.3%, p=0.008 | 153 [153–153]<br>Δ +50.0%, p=0.008 | 102 [102–102]<br>Δ +0.0%, p=1.000 | 102 [102–102]<br>Δ +0.0%, p=1.000 |
| Scroll feel: one notch, time to 90% of the distance (ms) | 165 [165–166] | 144 [144–145]<br>Δ -12.8%, p=0.008 | 145 [144–145]<br>Δ -12.3%, p=0.008 | 164 [164–166]<br>Δ -0.7%, p=0.548 | 162 [162–162]<br>Δ -2.1%, p=0.008 | 165 [165–166]<br>Δ -0.5%, p=0.690 |
| Scroll feel: one notch, time until it stops (ms) | 495 [495–496] | 204 [204–205]<br>Δ -58.8%, p=0.008 | 205 [204–205]<br>Δ -58.6%, p=0.008 | 514 [514–516]<br>Δ +3.8%, p=0.008 | 205 [205–206]<br>Δ -58.6%, p=0.008 | 495 [495–496]<br>Δ -0.2%, p=0.548 |
| Scroll feel: distance of 5 quick notches (px) | 510 [510–510] | 510 [510–510]<br>Δ +0.0%, p=1.000 | 701 [701–701]<br>Δ +37.5%, p=0.008 | 765 [765–765]<br>Δ +50.0%, p=0.008 | 510 [510–510]<br>Δ +0.0%, p=1.000 | 510 [510–510]<br>Δ +0.0%, p=1.000 |
| Scroll feel: 5 quick notches, time until it stops (ms) | 680 [679–681] | 246 [246–247]<br>Δ -63.8%, p=0.008 | 247 [245–250]<br>Δ -63.7%, p=0.008 | 696 [695–696]<br>Δ +2.3%, p=0.008 | 250 [250–251]<br>Δ -63.2%, p=0.008 | 681 [679–681]<br>Δ +0.1%, p=0.690 |
| Video playback CPU (% core) | 13.41 [12.84–13.59] | 13.98 [13.93–14.07]<br>Δ +4.2%, p=0.310 | 13.58 [12.76–13.59]<br>Δ +1.3%, p=1.000 | 13.86 [13.15–14.04]<br>Δ +3.4%, p=0.421 | 12.79 [12.60–13.68]<br>Δ -4.6%, p=0.841 | 13.85 [13.60–14.00]<br>Δ +3.3%, p=0.222 |
| Video dropped frames (%) | 0.18 [0.18–0.18] | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 | 0.18 [0.18–0.18]<br>Δ +0.0%, p=1.000 |
| Memory, Video playing (working set) (MiB) | 964 [962–965] | 963 [959–966]<br>Δ -0.1%, p=1.000 | 972 [967–978]<br>Δ +0.8%, p=0.056 | 971 [969–975]<br>Δ +0.7%, p=0.016 | 958 [950–961]<br>Δ -0.6%, p=0.095 | 967 [962–968]<br>Δ +0.3%, p=0.548 |
| Memory, Video playing (private working set) (MiB) | 387 [385–387] | 386 [382–388]<br>Δ -0.4%, p=1.000 | 388 [382–392]<br>Δ +0.2%, p=0.690 | 381 [380–385]<br>Δ -1.6%, p=0.310 | 392 [384–395]<br>Δ +1.4%, p=0.548 | 390 [386–391]<br>Δ +0.7%, p=0.548 |
| Memory, Video playing (private bytes) (MiB) | 699 [696–712] | 720 [719–721]<br>Δ +3.0%, p=0.056 | 724 [719–725]<br>Δ +3.6%, p=0.032 **worse** | 722 [720–722]<br>Δ +3.3%, p=0.032 **worse** | 727 [721–727]<br>Δ +4.0%, p=0.056 | 721 [697–723]<br>Δ +3.1%, p=0.548 |
