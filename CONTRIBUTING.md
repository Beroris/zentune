# Contributing

Thanks for helping. ZenTune's rule is simple: **a pref goes into a preset only with
measured evidence**, and a smaller preset that is proven beats a long one that is hoped.

## Proposing or challenging a pref

1. Open an issue that says:
   - what the pref does, and where Gecko or Zen reads it (a searchfox or GitHub link to the source)
   - the default in the current Zen release (`zentune explain <pref>` shows it, or about:config)
   - what you expect it to improve, and what it might cost
2. Measure it against baseline on your machine:

   ```
   zentune bench run --length medium --runs 5 --configs "baseline;mine:the.pref=value"
   ```

   Then attach the `report.md` and `run.json` from the results folder. Close Zen first, and
   leave the PC alone while it runs.
3. A pref is accepted when:
   - it shows a clear gain (p < 0.05 and above the noise floor),
   - it shows no clear regression on the other metrics,
   - it doesn't weaken security (see the `[security]` list in the catalogue),
   - and it doesn't break the checks in [docs/manual-testing.md](docs/manual-testing.md).

Results that show a pref does nothing are just as welcome: they belong in the "studied and
left out" list.

## Code

- Python 3.11+, standard library only. No runtime dependencies.
- Run the tests: `PYTHONPATH=src python -m unittest discover -s tests` (PowerShell:
  `$env:PYTHONPATH="src"; python -m unittest discover -s tests`).
- After editing `src/zentune/data/catalog.toml`, regenerate the docs and configs with
  `PYTHONPATH=src python -m zentune.docgen`. A test fails if you forget.
- After a new Zen release, refresh the defaults snapshot:
  `zentune bench defaults -o src/zentune/data/zen-defaults.json.gz`. Then update `zen_version`
  and `verified_on` in the catalogue, run the tests, and note it in the changelog.
- Anything that edits a profile must keep the guarantees in [docs/how-it-works.md](docs/how-it-works.md):
  - Zen is closed before anything is changed.
  - There is a backup first.
  - Unrelated prefs are untouched.
  - Restore puts back what was there.

  Add a test in `tests/test_engine.py` for any new path.

## Reporting a problem

Include:
- your OS, Zen version and preset
- the output of `zentune status` and `zentune audit`
- for performance problems, a profile from <https://profiler.firefox.com>
