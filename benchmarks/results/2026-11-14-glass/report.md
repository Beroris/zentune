# Glass look: what it costs

Zen 1.24.1b on Windows 11, Radeon RX 6800 XT, 300 Hz display. Compact mode with the sidebar
held open over the page, with and without the `glass` look (`zen.theme.acrylic-sidebar` and
`zen.theme.acrylic-urlbar`). Six sessions each, interleaved. Every session starts on a fresh
copy of a warmed profile, which is started and quit once before measuring. It then loads the
offline scroll page, measures CPU for 10 s with the page still, and records every frame of a
60-notch wheel scroll.

Made with [glass_bench.py](glass_bench.py):
`python glass_bench.py <out-dir> 6` with `src` on `PYTHONPATH`. Raw data in
[sessions.json](sessions.json); screenshots of each layout in [compact.png](compact.png) and
[compact-glass.png](compact-glass.png).

| Metric | Compact | Compact + glass | Change | p |
|---|---|---|---|---|
| Scroll frame time, 95th percentile (ms) | 3.34 [3.34–3.34] | 3.34 [3.34–3.34] | 0% | 1.000 |
| Slow scroll frames (%) | 0.00 [0.00–0.06] | 0.00 [0.00–0.06] | none | 1.000 |
| CPU while scrolling, all processes (% of a core) | 9.75 [9.31–10.63] | 13.76 [11.73–14.27] | +41% | 0.002 |
| of which the GPU process (% of a core) | 4.23 [4.01–4.36] | 7.51 [6.66–7.77] | +78% | 0.002 |
| CPU with the page still (% of a core) | 3.71 [3.52–3.83] | 3.82 [3.60–5.37] | +3% | 0.240 |
| of which the GPU process (% of a core) | 0.03 [0.03–0.03] | 0.04 [0.04–1.04] | +0.01 points | 0.002 |

Medians, with the range across sessions in brackets; p from a Mann-Whitney U test. A slow
frame is one more than 1.5 refresh intervals late. Both layouts had one slow frame in two of
the six sessions.

**Reading it.** Glass costs no smoothness: frame times were identical. Blurring what moves behind
the sidebar costs about 4 points of one CPU core while scrolling, most of it in the GPU process
that hands the blur to the graphics card. With nothing moving there is nothing to re-blur, and
the cost is close to zero. On a laptop, that extra work while scrolling means a little more battery.
