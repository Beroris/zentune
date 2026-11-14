"""`zentune bench ...` subcommands."""

from __future__ import annotations

import gzip
import json
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from .. import catalog as catalog_mod
from ..prefsfile import PrefValue
from ..profiles import platform_key, running_zen_processes


def parse_value(text: str) -> PrefValue:
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _preset_prefs(cat, key: str) -> dict:
    here = platform_key()
    return {k: v for k, v in cat.presets[key].prefs.items() if k not in cat.prefs or here in cat.prefs[k].platforms}


def parse_config(spec: str, cat) -> "Config":
    """baseline | <preset> | name:item,item,...

    Each item is pref=value, @preset (that preset's prefs), @scroll-feel or @look (their prefs),
    +path/to/extension.xpi (installed into the profile), or trust-sites (uBlock Origin trusts,
    that is switches itself off for, the real sites under test)."""
    from .runner import Config
    if spec == "baseline":
        return Config("baseline", {})
    if spec in cat.presets:
        return Config(spec, _preset_prefs(cat, spec))
    if ":" not in spec:
        raise ValueError(f"unknown configuration {spec!r}: use baseline, a preset name, or name:pref=value,...")
    name, _, body = spec.partition(":")
    prefs: dict = {}
    extensions: list[str] = []
    trust = False
    for item in filter(None, (i.strip() for i in body.split(","))):
        if item == "trust-sites":
            trust = True
            continue
        if item.startswith("+"):
            xpi = Path(item[1:])
            if not xpi.is_file():
                raise FileNotFoundError(f"extension not found: {xpi}")
            extensions.append(str(xpi.resolve()))
            continue
        if item.startswith("@"):
            key = item[1:]
            if key in cat.presets:
                prefs.update(_preset_prefs(cat, key))
            elif key in cat.scroll_feels:
                prefs.update(cat.scroll_feels[key].prefs)
            elif key in cat.looks:
                prefs.update(cat.looks[key].prefs)
            else:
                raise ValueError(f"unknown preset, scroll feel or look {key!r} in {spec!r}")
            continue
        k, eq, v = item.partition("=")
        if not eq:
            raise ValueError(f"bad pref setting {item!r} in {spec!r}")
        prefs[k.strip()] = parse_value(v.strip())
    if trust:
        from .realweb import UBLOCK_ORIGIN
        from .runner import extension_id
        if UBLOCK_ORIGIN not in {extension_id(x) for x in extensions}:
            raise ValueError(f"trust-sites in {spec!r} needs uBlock Origin (+ublock_origin.xpi) in the same configuration")
    return Config(name, prefs, extensions, trust)


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def resolve_zen(path: str | None) -> Path:
    from .runner import find_zen
    if path:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Zen binary not found: {p}")
        return p
    found = find_zen()
    if not found:
        raise FileNotFoundError("could not find Zen; pass --zen <path to the zen executable>")
    return found


def cmd_run(args, cat) -> int:
    from .runner import ALL_SCENARIOS, MEDIUM, OPTIONAL_SCENARIOS, QUICK, Durations, run_benchmark
    binary = resolve_zen(args.zen)
    configs = [parse_config(s.strip(), cat) for s in args.configs.split(";" if ";" in args.configs else ",")]
    if configs[0].name != "baseline":
        configs.insert(0, parse_config("baseline", cat))
    for xpi in args.extension or []:
        if not Path(xpi).is_file():
            raise FileNotFoundError(f"extension not found: {xpi}")
        for c in configs:
            if str(Path(xpi).resolve()) not in c.extensions:
                c.extensions.append(str(Path(xpi).resolve()))
    if args.reference and args.reference not in {c.name for c in configs}:
        raise ValueError(f"--reference {args.reference!r} is not one of the configurations")
    scenarios = tuple(s for s in (args.scenarios.split(",") if args.scenarios else ALL_SCENARIOS))
    bad = set(scenarios) - set(ALL_SCENARIOS) - set(OPTIONAL_SCENARIOS)
    if bad:
        raise ValueError(f"unknown scenario(s): {', '.join(sorted(bad))}")
    d = {"quick": QUICK, "medium": MEDIUM, "full": Durations()}[args.length]
    others = running_zen_processes()
    if others:
        log(f"Warning: Zen is already running ({len(others)} processes). The benchmark uses its own "
            "throwaway profiles and will not touch yours, but the extra load makes results noisy. "
            "Close Zen for numbers worth publishing.")
    out = Path(args.out) if args.out else Path("benchmarks/results") / datetime.now().strftime("%Y%m%d-%H%M%S")
    t0 = time.time()
    if any(c.trust_sites for c in configs) and "realweb" not in scenarios:
        raise ValueError("trust-sites only matters with the realweb scenario")
    run_benchmark(binary, configs, args.runs, out, d, scenarios, Path(args.video) if args.video else None,
                  log, args.keep_profiles, args.sites)
    from .stats import report
    (out / "report.md").write_text(report(out), "utf-8")
    if args.reference and args.reference != "baseline":
        (out / f"report-vs-{args.reference}.md").write_text(report(out, args.reference), "utf-8")
    log(f"Finished in {(time.time() - t0) / 60:.0f} min. Report: {out / 'report.md'}")
    return 0


def cmd_report(args, cat) -> int:
    from .stats import report
    text = report(Path(args.folder), args.reference)
    if args.output:
        Path(args.output).write_text(text, "utf-8")
        print(f"Wrote {args.output}")
    else:
        sys.stdout.write(text)
    return 0


def cmd_defaults(args, cat) -> int:
    """Dump every default pref of a Zen build (used to refresh ZenTune's snapshot)."""
    from .runner import BENCH_PREFS, Browser, read_application_ini, write_user_js
    binary = resolve_zen(args.zen)
    app = read_application_ini(binary)
    prof = Path(tempfile.mkdtemp(prefix="zentune-defaults-"))
    try:
        write_user_js(prof, {})
        b = Browser(binary, prof)
        b.start()
        try:
            data = b.chrome("""
              const b = Services.prefs.getDefaultBranch(""); const out = {};
              for (const name of b.getChildList("")) { try {
                const t = b.getPrefType(name); let v;
                if (t == b.PREF_BOOL) v = b.getBoolPref(name); else if (t == b.PREF_INT) v = b.getIntPref(name);
                else if (t == b.PREF_STRING) v = b.getStringPref(name); else continue;
                out[name] = [v, Services.prefs.prefIsLocked(name)]; } catch (e) {} }
              return {prefs: out, platform: Services.appinfo.platformVersion, os: Services.appinfo.OS};""")
        finally:
            b.quit()
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    # The benchmark's own prefs are user values, not defaults, so they don't leak in here.
    doc = {"meta": {"zen": app.get("Version"), "firefox": data["platform"], "build_id": app.get("BuildID"),
                    "os": data["os"], "source": 'Services.prefs.getDefaultBranch("") on a fresh profile'},
           "prefs": data["prefs"]}
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    out = Path(args.output)
    out.write_bytes(gzip.compress(raw, 9, mtime=0) if out.suffix == ".gz" else raw)
    print(f"Wrote {len(data['prefs'])} defaults from Zen {app.get('Version')} to {out}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("bench", help="run or report reproducible benchmarks (launches Zen with throwaway profiles)")
    bsub = p.add_subparsers(dest="bench_command", required=True, metavar="bench-command")

    r = bsub.add_parser("run", help="benchmark configurations against baseline")
    r.add_argument("--zen", help="path to the zen executable (default: the usual install location)")
    r.add_argument("--configs", default="baseline,balanced,lightweight,performance",
                   help="comma-separated: baseline, preset names, or name:item,item,... where an item is "
                        "pref=value, @preset, @scroll-feel or +extension.xpi "
                        "(separate configurations with ';' when one has several items)")
    r.add_argument("--extension", action="append", metavar="XPI",
                   help="install this signed extension in every configuration, baseline included (repeatable)")
    r.add_argument("--reference", help="also write report-vs-NAME.md, comparing against this configuration")
    r.add_argument("--runs", type=int, default=5, help="sessions per configuration (default 5)")
    r.add_argument("--scenarios", help="comma-separated, from: startup,idle,tabs,switch,close,newtab,scroll,video "
                                        "(the default set) and scrollfeel,scrollstress,realweb (realweb loads live "
                                        "sites and needs the internet)")
    r.add_argument("--sites", choices=("news", "everyday"), default="news",
                   help="which live sites the realweb scenario loads: news (ad-heavy front pages, the default) "
                        "or everyday (AI chat sites, Google, YouTube, Wikipedia and a localhost page)")
    r.add_argument("--length", choices=("quick", "medium", "full"), default="full",
                   help="quick: ~1.5 min/session, to check the harness works; medium: ~5 min; full: ~9 min (default)")
    r.add_argument("--video", help="video file for the playback scenario (default: record one in the browser)")
    r.add_argument("--out", help="results folder (default: benchmarks/results/<timestamp>)")
    r.add_argument("--keep-profiles", action="store_true", help="keep the throwaway profiles for inspection")
    r.set_defaults(fn=cmd_run)

    rp = bsub.add_parser("report", help="summarise a results folder as Markdown")
    rp.add_argument("folder")
    rp.add_argument("-o", "--output")
    rp.add_argument("--reference", default="baseline", help="configuration to compare against (default baseline)")
    rp.set_defaults(fn=cmd_report)

    d = bsub.add_parser("defaults", help="dump a Zen build's default prefs (to refresh the audit snapshot)")
    d.add_argument("--zen")
    d.add_argument("-o", "--output", default="zen-defaults.json.gz")
    d.set_defaults(fn=cmd_defaults)
