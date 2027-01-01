"""zentune: inspect, apply and undo evidence-based Zen Browser presets."""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

from . import __version__, catalog as catalog_mod, engine, profiles as profiles_mod
from .audit import UBLOCK_ORIGIN_URL, audit
from .prefsfile import format_statement, format_value

EXIT_OK, EXIT_ERROR, EXIT_CANCELLED = 0, 1, 2


def out(text: str = "") -> None:
    print(text)


def wrap(text: str, indent: str = "    ", width: int = 88) -> str:
    return textwrap.fill(" ".join(text.split()), width=width, initial_indent=indent, subsequent_indent=indent)


def fmt(v) -> str:
    return "(unset)" if v is None else format_value(v)


def confirm(question: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        out(f"{question} [y/N] -> no (not an interactive terminal; pass --yes to confirm)")
        return False
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


# ---- profile selection ------------------------------------------------------------------

def resolve_profile(args) -> profiles_mod.Profile:
    found = profiles_mod.discover()
    if args.profile:
        return profiles_mod.pick(found, args.profile)
    chosen = profiles_mod.default_profile(found)
    if chosen is None:
        if not found:
            raise LookupError("no Zen profiles found; pass --profile <folder>")
        names = "\n".join(f"  {p.label}  {p.path}" for p in found)
        raise LookupError(f"several Zen profiles found; choose one with --profile:\n{names}")
    return chosen


def describe_profile(p: profiles_mod.Profile) -> str:
    version = f", last opened by Zen {p.last_version}" if p.last_version else ""
    return f"{p.name}  [{p.path}]{version}"


# ---- commands ---------------------------------------------------------------------------

def cmd_profiles(args, cat) -> int:
    found = profiles_mod.discover()
    if not found:
        out("No Zen profiles found. Looked in:")
        for r in profiles_mod.candidate_roots():
            out(f"  {r}")
        return EXIT_OK
    default = profiles_mod.default_profile(found)
    for p in found:
        flags = []
        if default is not None and p.path == default.path:
            flags.append("used by default")
        lock = profiles_mod.profile_lock_status(p.path)
        if lock.locked:
            flags.append("Zen is running it")
        if (p.path / "user.js").exists():
            flags.append("has user.js")
        try:
            st = engine.load_state(p)
            if st:
                flags.append(f"ZenTune: {st.preset}")
        except engine.BrokenStateError:
            flags.append("ZenTune: its record can't be read (see `zentune status`)")
        out(f"* {p.name}")
        out(f"    folder:  {p.path}")
        out(f"    version: {p.last_version or 'never opened'}")
        if flags:
            out(f"    status:  {', '.join(flags)}")
    return EXIT_OK


def cmd_presets(args, cat) -> int:
    for key in catalog_mod.PRESET_ORDER:
        pr = cat.presets[key]
        out(f"{pr.title}  ({key})")
        out(wrap(pr.summary))
        for name, value in pr.prefs.items():
            out(f"      {format_statement(name, value)}")
        if not pr.prefs:
            out("      (sets nothing: Zen's defaults)")
        out()
    out("Scroll feel (optional, with any preset: --scroll <feel>). Taste, not speed:")
    out(f"  {'zen':9} Zen's own smooth scrolling (the default)")
    for key, feel in cat.scroll_feels.items():
        out(f"  {key:9} {feel.summary}")
    out()
    out("Looks (optional, any number, with any preset: --look <look>,<look>). Taste, not speed:")
    for key, look in cat.looks.items():
        out(f"  {key:16} {look.summary}")
    out()
    out(f"Checked against {cat.verified_on}. `zentune explain <pref>` gives the reasoning.")
    return EXIT_OK


def cmd_explain(args, cat) -> int:
    name = args.name
    if name in cat.presets:
        pr = cat.presets[name]
        out(f"{pr.title} preset")
        out(wrap(pr.description or pr.summary, "  "))
        out()
        for pref in pr.prefs:
            out(f"  - {pref}: {cat.prefs[pref].summary}")
        return EXIT_OK
    if name in cat.scroll_feels:
        feel = cat.scroll_feels[name]
        out(f"{feel.title} scroll feel  (zentune apply <preset> --scroll {name})")
        out(wrap(feel.description or feel.summary, "  "))
        out()
        for pref, value in feel.prefs.items():
            out(f"  {format_statement(pref, value)}")
        return EXIT_OK
    if name in cat.looks:
        look = cat.looks[name]
        out(f"{look.title} look  (zentune apply <preset> --look {name})")
        out(wrap(look.description or look.summary, "  "))
        out()
        for pref, value in look.prefs.items():
            info = cat.prefs[pref]
            where = "" if len(info.platforms) == 3 else f"   ({', '.join(info.platforms)} only)"
            out(f"  {format_statement(pref, value)}{where}")
        return EXIT_OK
    info = cat.prefs.get(name)
    defaults = catalog_mod.zen_defaults()
    if info is None:
        d = defaults.get(name)
        if d is None:
            out(f"{name} is not in ZenTune's catalogue and has no default in Zen "
                f"{catalog_mod.zen_defaults_meta().get('zen')}.")
        else:
            out(f"{name} is not in ZenTune's catalogue. Zen default: {fmt(d[0])}{' (locked)' if d[1] else ''}.")
        return EXIT_ERROR
    used_in = [k for k, p in cat.presets.items() if name in p.prefs]
    feels = [k for k, f in cat.scroll_feels.items() if name in f.prefs]
    looks = [k for k, lk in cat.looks.items() if name in lk.prefs]
    out(name)
    out(f"  {info.summary}")
    out(f"  area: {info.area}   status: {info.status}   risk: {info.risk}   "
        f"platforms: {', '.join(info.platforms)}")
    out(f"  Zen default: {fmt(info.default)}  ({cat.verified_on})")
    if used_in:
        out("  presets: " + ", ".join(f"{k} = {fmt(cat.presets[k].prefs[name])}" for k in used_in))
    if feels:
        out("  scroll feels: " + ", ".join(f"{k} = {fmt(cat.scroll_feels[k].prefs[name])}" for k in feels))
    if looks:
        out("  looks: " + ", ".join(f"{k} = {fmt(cat.looks[k].prefs[name])}" for k in looks))
    out("  Why:")
    out(wrap(info.why))
    if info.tradeoff:
        out("  Tradeoff:")
        out(wrap(info.tradeoff))
    if info.evidence:
        out("  Evidence:")
        out(wrap(info.evidence))
    for s in info.sources:
        out(f"    - {s}")
    return EXIT_OK


ACTION_LABEL = {
    "set": "change",
    "same": "already set",
    "keep-user-js": "CONFLICT (kept)",
    "keep-about-config": "CONFLICT (kept)",
    "locked": "skipped (locked)",
    "type-mismatch": "skipped (type)",
    "other-platform": "skipped (other OS)",
}


def print_plan(plan: engine.Plan) -> None:
    out(f"Profile: {describe_profile(plan.profile)}")
    out(f"Preset:  {plan.preset.title}")
    checked = catalog_mod.zen_defaults_meta().get("zen")
    if plan.profile.last_version and checked and plan.profile.last_version != checked:
        out(f"Note: ZenTune was checked against Zen {checked}; this profile was last opened by Zen "
            f"{plan.profile.last_version}. Values are written even where they may already be the default.")
    if plan.view.state:
        out(f"Replaces the {plan.view.state.preset} preset applied {plan.view.state.applied_at}.")
    out()
    for c in plan.changes:
        label = ACTION_LABEL[c.action]
        if c.action == "set" and c.note:
            label = "change (override)" if "override" in c.note else "change"
        out(f"  [{label}] {c.name}")
        out(f"      {fmt(c.current)}  ->  {fmt(c.target)}    now from: {c.source}")
        if c.note:
            out(f"      {c.note}")
    out()
    n = len(plan.to_write)
    out(f"{n} pref{'s' if n != 1 else ''} to write; {len(plan.conflicts)} conflict"
        f"{'s' if len(plan.conflicts) != 1 else ''} kept as they are.")
    if plan.view.parse_errors:
        out("Note: parts of your pref files could not be read:")
        for e in plan.view.parse_errors[:10]:
            out(f"  {e}")


def split_looks(value: str | None) -> tuple[str, ...]:
    return tuple(x.strip() for x in (value or "").split(",") if x.strip())


NO_TOP_BAR = "zen.view.experimental-no-window-controls"
BUTTONS_LEFT = "zen.view.experimental-force-window-controls-left"


def warn_window_buttons(plan, preset) -> None:
    """Collapsing the strip above the page hides the window buttons on Windows and Linux unless
    they are in the sidebar. If the user's own value keeps them out of it, say so."""
    if NO_TOP_BAR not in preset.prefs or profiles_mod.platform_key() == "macos":
        return
    kept = [c for c in plan.conflicts if c.name == BUTTONS_LEFT and c.current is False]
    if kept:
        out(f"Warning: you set {BUTTONS_LEFT} to false yourself, so the window buttons stay in the strip "
            "that no-top-bar removes, and you would have no minimise/maximise/close buttons. Use --override, "
            "or leave out no-top-bar.")


def cmd_apply(args, cat) -> int:
    preset = cat.preset(args.preset, args.scroll, split_looks(args.look))
    if not preset.prefs:
        out(wrap(preset.description or preset.summary))
        out()
        out(f"Nothing to apply: the {preset.title} preset sets no prefs. "
            "To go back to Zen's defaults from another preset, run `zentune restore`.")
        return EXIT_OK
    profile = resolve_profile(args)
    plan = engine.plan(profile, preset, cat, override=args.override)
    print_plan(plan)
    old_scroll = plan.view.state.scroll if plan.view.state else None
    if old_scroll and old_scroll != preset.scroll:
        out(f"Note: this drops the {old_scroll} scroll feel you applied before. "
            f"Add --scroll {old_scroll} to keep it.")
    dropped = [k for k in (plan.view.state.looks if plan.view.state else []) if k not in preset.looks]
    if dropped:
        out(f"Note: this drops the look(s) you applied before: {', '.join(dropped)}. "
            f"Add --look {','.join(dropped)} to keep them.")
    warn_window_buttons(plan, preset)
    if args.dry_run:
        out("Dry run: nothing was changed.")
        return EXIT_OK
    if not plan.to_write and not plan.view.block and not plan.view.state:
        out("Nothing to do.")
        return EXIT_OK
    lock = profiles_mod.profile_lock_status(profile.path)
    if lock.locked:
        out(f"Zen is running with this profile ({lock.detail}). Quit Zen, then run this again.")
        return EXIT_ERROR
    if not confirm("Back up and apply these changes?", args.yes):
        out("Cancelled; nothing was changed.")
        return EXIT_CANCELLED
    result = engine.apply(plan, cat)
    out(f"Done. Backup: {result.backup}")
    out(f"ZenTune's block is at the end of {result.user_js}. It takes effect the next time Zen starts.")
    out("Undo it any time with `zentune restore`.")
    return EXIT_OK


def cmd_restore(args, cat) -> int:
    profile = resolve_profile(args)
    out(f"Profile: {describe_profile(profile)}")
    lock = profiles_mod.profile_lock_status(profile.path)
    if args.backup:
        backups = engine.list_backups(profile)
        if not backups:
            out("This profile has no ZenTune backups.")
            return EXIT_ERROR
        target = engine.latest_backup(profile) if args.backup == "latest" else next(
            (b for b in backups if b.name == args.backup), None)
        if target is None and args.backup == "latest":
            out("This profile has no backup made by `zentune apply`. `zentune backups` lists the others.")
            return EXIT_ERROR
        if target is None:
            out(f"No backup named {args.backup!r}. `zentune backups` lists them.")
            return EXIT_ERROR
        out(f"This copies user.js and prefs.js from {target} back over the current files.")
        out("Any setting changed since that backup will be lost.")
        preset = engine.backup_preset(target)
        if preset:
            out(f"The {preset} preset was applied at that time, so it comes back. "
                "`zentune restore` removes it afterwards.")
        if args.dry_run:
            out("Dry run: nothing was changed.")
            return EXIT_OK
        if lock.locked:
            out(f"Zen is running with this profile ({lock.detail}). Quit Zen, then run this again.")
            return EXIT_ERROR
        if not confirm("Restore this backup?", args.yes):
            out("Cancelled; nothing was changed.")
            return EXIT_CANCELLED
        safety = engine.restore_backup(profile, target)
        out(f"Restored. The files it replaced are in {safety}.")
        return EXIT_OK

    view = engine.read_profile(profile)
    if view.state is not None:
        engine.check_record(view)
    if view.state is None and not view.block:
        out("ZenTune has not been applied to this profile; nothing to restore.")
        return EXIT_OK
    if view.state is None:
        out("This removes ZenTune's block from user.js. It can't put prefs.js back: ZenTune's record of what "
            "was there is missing. `zentune backups` lists copies from before.")
    else:
        out("This removes ZenTune's block from user.js and puts prefs.js back as it was:")
        for name, mp in view.state.prefs.items():
            before = "remove the entry (back to Zen's default)" if mp.prefs_js_before is None \
                else f"set back to {fmt(mp.prefs_js_before)}"
            out(f"  {name}: {before}")
    for note in view.restore_notes:
        out(f"  note: {note}")
    if args.dry_run:
        out("Dry run: nothing was changed.")
        return EXIT_OK
    if lock.locked:
        out(f"Zen is running with this profile ({lock.detail}). Quit Zen, then run this again.")
        return EXIT_ERROR
    if not confirm("Back up and restore?", args.yes):
        out("Cancelled; nothing was changed.")
        return EXIT_CANCELLED
    result = engine.restore(profile)
    done = "Restored." if view.state else "Removed the block; prefs.js was left as it is."
    out(f"{done} Backup of the files before restoring: {result.backup}")
    if result.deleted_user_js:
        out("user.js held only ZenTune's block, so it was removed.")
    return EXIT_OK


def cmd_status(args, cat) -> int:
    profile = resolve_profile(args)
    out(f"Profile: {describe_profile(profile)}")
    lock = profiles_mod.profile_lock_status(profile.path)
    out(f"Zen running with it: {'yes' if lock.locked else 'no'}")
    st = engine.status(profile)
    if st.state is None:
        out("ZenTune: not applied." + ("  (A ZenTune block is in user.js without its state file;"
                                       " `zentune restore` removes it.)" if st.block else ""))
        return EXIT_OK
    scroll = f" with {st.state.scroll} scrolling" if st.state.scroll else ""
    if st.state.looks:
        scroll += f", look: {', '.join(st.state.looks)}"
    out(f"ZenTune: {st.state.preset} preset{scroll}, applied {st.state.applied_at} by ZenTune {st.state.zentune_version}")
    out(f"Prefs managed: {len(st.state.prefs)}")
    if not st.block:
        out("Warning: the block is missing from user.js; `zentune restore` will still revert prefs.js.")
    if st.pending:
        out(f"Waiting for Zen to start: {len(st.pending)} pref(s) not active yet.")
    if st.drift:
        out("Changed since applying (restore will leave these alone):")
        for n in st.drift:
            out(f"  {n}")
    return EXIT_OK


def cmd_backups(args, cat) -> int:
    profile = resolve_profile(args)
    backups = engine.list_backups(profile)
    if not backups:
        out("No ZenTune backups for this profile.")
        return EXIT_OK
    for b in backups:
        files = ", ".join(sorted(x.name for x in b.iterdir() if x.name != "manifest.json"))
        out(f"{b.name}    ({files})")
    out(f"Folder: {backups[0].parent}")
    return EXIT_OK


KIND_TITLES = {
    "security": "Security-relevant prefs changed from Zen's default (review these)",
    "type-mismatch": "Wrong value type (Gecko ignores these)",
    "locked": "Locked by Zen (no effect)",
    "duplicate": "Set more than once",
    "catalog": "Studied by ZenTune and left out of its presets",
    "unknown": "Not defined in this Zen build",
    "redundant": "Same as Zen's default (harmless, but does nothing)",
}


def cmd_audit(args, cat) -> int:
    profile = resolve_profile(args)
    rep = audit(profile, cat)
    out(f"Profile: {describe_profile(profile)}")
    out(f"Defaults compared against: Zen {rep.defaults_version}")
    if profile.last_version and profile.last_version != rep.defaults_version:
        out(f"Note: this profile was last opened by Zen {profile.last_version}; some defaults may differ.")
    out(f"user.js: {rep.user_js_count} prefs outside ZenTune's block.  "
        f"prefs.js: {rep.prefs_js_count} saved values.")
    if rep.block:
        out(f"ZenTune block: {len(rep.block)} prefs.")
    active = [b for b in rep.blockers if b["active"]]
    if active:
        out("Content blocker: " + ", ".join(f"{b['name']} {b['version']}" for b in active) + ".")
    else:
        disabled = [b["name"] for b in rep.blockers]
        out("Content blocker: none" + (f" active ({', '.join(disabled)} is installed but disabled)" if disabled else "")
            + ". Ads and trackers are most of the weight of many sites; uBlock Origin blocks them. "
            f"See the README for measurements. {UBLOCK_ORIGIN_URL}")
    for kind in KIND_TITLES:
        items = rep.by_kind(kind)
        if not items:
            continue
        out()
        out(f"{KIND_TITLES[kind]}: {len(items)}")
        limit = None if args.all or kind != "redundant" else 15
        for f in items[:limit]:
            out(f"  {f.pref} = {fmt(f.value)}")
            if kind not in ("redundant",):
                out(wrap(f.detail, "      "))
        if limit and len(items) > limit:
            out(f"  ... and {len(items) - limit} more (--all shows them)")
    for e in rep.parse_errors:
        out(f"parse problem: {e}")
    if not rep.findings and not rep.parse_errors:
        out("Nothing to report.")
    return EXIT_OK


def cmd_export(args, cat) -> int:
    text = render_user_js(cat, args.preset, args.scroll, split_looks(args.look))
    if args.output:
        Path(args.output).write_text(text, "utf-8", newline="\n")
        out(f"Wrote {args.output}")
    else:
        sys.stdout.write(text)
    return EXIT_OK


def render_user_js(cat, key: str, scroll: str | None = None, looks: tuple[str, ...] = ()) -> str:
    pr = cat.preset(key, scroll, looks)
    command = (f"zentune export {key}" + (f" --scroll {pr.scroll}" if pr.scroll else "")
               + (f" --look {','.join(pr.looks)}" if pr.looks else ""))
    lines = [
        f"// ZenTune {pr.title} preset, for manual use.",
        f"// Checked against {cat.verified_on}. Generated by `{command}`; do not edit by hand.",
        "//",
        "// The zentune tool applies this safely, with backups and a real restore. If you paste it into",
        "// user.js yourself, note that deleting these lines later does NOT reset the prefs: each value",
        "// stays in prefs.js until you reset it in about:config.",
        "//",
    ]
    for line in textwrap.wrap(" ".join(pr.summary.split()), 92):
        lines.append(f"// {line}")
    lines.append("")
    if not pr.prefs:
        for line in textwrap.wrap(" ".join(pr.description.split()), 92):
            lines.append(f"// {line}")
    for name, value in pr.prefs.items():
        info = cat.prefs[name]
        where = "" if len(info.platforms) == 3 else f" Only for {', '.join(info.platforms)}; leave it out elsewhere."
        lines.append(f"// {info.summary} Zen default: {fmt(info.default)}.{where}")
        lines.append(format_statement(name, value))
    return "\n".join(lines) + "\n"


# ---- argument parsing ---------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="zentune", description=__doc__)
    ap.add_argument("--version", action="version", version=f"zentune {__version__}")
    sub = ap.add_subparsers(dest="command", required=True, metavar="command")

    def with_profile(p):
        p.add_argument("-p", "--profile", help="profile folder, folder name or profile name "
                                               "(default: the profile Zen opens by default)")
        return p

    sub.add_parser("profiles", help="list Zen profiles on this computer").set_defaults(fn=cmd_profiles)
    sub.add_parser("presets", help="list the presets and what they set").set_defaults(fn=cmd_presets)
    p = sub.add_parser("explain", help="explain a pref or a preset")
    p.add_argument("name")
    p.set_defaults(fn=cmd_explain)

    p = with_profile(sub.add_parser("audit", help="review a profile's user.js against Zen's defaults"))
    p.add_argument("--all", action="store_true", help="list every finding")
    p.set_defaults(fn=cmd_audit)

    for name, help_text, dry in (("diff", "show what a preset would change (changes nothing)", True),
                                 ("apply", "back up the profile, then apply a preset", False)):
        p = with_profile(sub.add_parser(name, help=help_text))
        p.add_argument("preset", choices=catalog_mod.PRESET_ORDER)
        p.add_argument("--scroll", metavar="FEEL",
                       help="also set how the mouse wheel scrolls: zen (default), sharp, instant or natural")
        p.add_argument("--look", metavar="LOOKS",
                       help="also change how Zen looks: one or more of " + ", ".join(catalog_mod.load().looks)
                            + ", separated by commas (see `zentune presets`)")
        p.add_argument("--override", action="store_true",
                       help="replace values you set yourself (default: keep them and report a conflict)")
        if not dry:
            p.add_argument("-n", "--dry-run", action="store_true", help="show the plan only")
            p.add_argument("-y", "--yes", action="store_true", help="don't ask for confirmation")
        p.set_defaults(fn=cmd_apply, dry_run=dry, yes=False)

    p = with_profile(sub.add_parser("restore", help="undo ZenTune on a profile"))
    p.add_argument("--backup", metavar="NAME", help="copy a backup back verbatim instead "
                                                    "('latest', the one the last apply made, or a name "
                                                    "from `zentune backups`)")
    p.add_argument("-n", "--dry-run", action="store_true", help="show what would happen only")
    p.add_argument("-y", "--yes", action="store_true", help="don't ask for confirmation")
    p.set_defaults(fn=cmd_restore)

    with_profile(sub.add_parser("status", help="show whether ZenTune is applied")).set_defaults(fn=cmd_status)
    with_profile(sub.add_parser("backups", help="list a profile's backups")).set_defaults(fn=cmd_backups)

    p = sub.add_parser("export", help="print a preset as a plain user.js snippet")
    p.add_argument("preset", choices=catalog_mod.PRESET_ORDER)
    p.add_argument("--scroll", metavar="FEEL", help="include a scroll feel (see `zentune presets`)")
    p.add_argument("--look", metavar="LOOKS", help="include looks, separated by commas (see `zentune presets`)")
    p.add_argument("-o", "--output", help="write to this file instead of the terminal")
    p.set_defaults(fn=cmd_export)

    from .bench import cli as bench_cli
    bench_cli.register(sub)
    return ap


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except (ValueError, OSError):
            pass
    args = build_parser().parse_args(argv)
    try:
        cat = catalog_mod.load()
        return args.fn(args, cat)
    except (LookupError, OSError, engine.ZenRunningError, RuntimeError, ValueError) as exc:
        print(f"zentune: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("\nzentune: cancelled", file=sys.stderr)
        return EXIT_CANCELLED
