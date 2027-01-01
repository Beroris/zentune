"""Plan, apply and undo ZenTune presets on a profile.

How Gecko treats the two files decides the design:

* ``prefs.js`` is Zen's own record of every pref that differs from its default. Zen
  rewrites it while running and on exit, so it may only be edited while Zen is closed.
* ``user.js`` is read at every startup, after prefs.js, and its values win. They are
  then saved into prefs.js. Removing a line from user.js therefore does *not* undo
  it: the value stays in prefs.js until something resets it.

So ZenTune keeps its prefs in one clearly marked block at the end of user.js, leaving
everything else in the file alone, and records in ``zentune/state.json`` what prefs.js
held for each pref beforehand. Restoring removes the block and puts those prefs.js
entries back exactly: deleting the ones that did not exist, re-setting the ones that
did. Each apply or restore first copies user.js, prefs.js and the state to a
timestamped backup folder, which `zentune restore --backup` can copy back verbatim.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .catalog import Catalog, Preset, zen_defaults, zen_defaults_meta
from .prefsfile import (PrefsFile, PrefValue, append_statement, format_statement, format_value,
                        newline_style, read_text, remove_statements, replace_statement, same_value,
                        value_type, write_text_atomic)
from .profiles import Profile, platform_key, profile_lock_status

BLOCK_BEGIN = "// ==== ZenTune managed block: begin ===="
BLOCK_END = "// ==== ZenTune managed block: end ===="
# Never across a second first line: what is between two blocks is the user's.
_BLOCK_RE = re.compile(re.escape(BLOCK_BEGIN) + r"(?:(?!" + re.escape(BLOCK_BEGIN) + r").)*?"
                       + re.escape(BLOCK_END) + r"[^\S\r\n]*(\r?\n)?", re.S)

STATE_DIR = "zentune"
STATE_FILE = "state.json"
BACKUP_DIR = "backups"


class ZenRunningError(RuntimeError):
    pass


class BrokenBlockError(ValueError):
    pass


class BrokenStateError(ValueError):
    pass


# ---- the managed block in user.js -----------------------------------------------------

def split_block(text: str) -> tuple[str, str | None]:
    """Return user.js without ZenTune's block, and the block (or None).

    Refuses a block that lost its first or last line: nothing then says which lines are
    ZenTune's and which are the user's."""
    for marker, lost in ((BLOCK_BEGIN, BLOCK_END), (BLOCK_END, BLOCK_BEGIN)):
        # Blanked out rather than removed, so that the line number is the file's own.
        rest = _BLOCK_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
        at = rest.find(marker)
        if at != -1:
            raise BrokenBlockError(
                f"ZenTune's block in user.js is damaged: line {text.count(chr(10), 0, at) + 1} has one end of it, "
                f"and this line is missing:\n  {lost}\n"
                "Nothing was changed. Put that line back, or delete what is left of the block "
                "(only ZenTune's own lines), then run this again.")
    blocks = list(_BLOCK_RE.finditer(text))
    if not blocks:
        return text, None
    found = blocks[-1].group(0)
    stripped = _BLOCK_RE.sub("", text)
    # Drop the blank line that apply() puts before the block.
    stripped = re.sub(r"(\r?\n)[^\S\r\n]*(\r?\n)\Z", r"\1", stripped)
    return stripped, found


def render_block(preset: Preset, prefs: list[tuple[str, PrefValue, str]], nl: str, when: str) -> str:
    lines = [
        BLOCK_BEGIN,
        f"// Preset: {preset.title} | ZenTune {__version__} | applied {when}",
        "// ZenTune writes and removes this block. To undo it properly run `zentune restore`;",
        "// deleting the block by hand leaves its values behind in prefs.js.",
    ]
    width = max((len(format_statement(n, v)) for n, v, _ in prefs), default=0)
    for name, value, note in prefs:
        stmt = format_statement(name, value)
        lines.append(f"{stmt.ljust(width)}  // {note}" if note else stmt)
    lines.append(BLOCK_END)
    return nl.join(lines) + nl


def block_prefs(block: str | None) -> dict[str, PrefValue]:
    return PrefsFile.parse(block).values() if block else {}


# ---- state ------------------------------------------------------------------------

@dataclass
class ManagedPref:
    target: PrefValue
    # What prefs.js held before ZenTune touched it; None means "no entry" (the default).
    prefs_js_before: PrefValue | None


@dataclass
class State:
    preset: str
    applied_at: str
    zentune_version: str
    created_user_js: bool
    backup: str
    prefs: dict[str, ManagedPref] = field(default_factory=dict)
    scroll: str | None = None     # scroll feel applied with the preset, if any
    looks: list[str] = field(default_factory=list)   # looks applied with the preset

    def to_json(self) -> str:
        d = asdict(self)
        return json.dumps(d, indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> "State":
        d = json.loads(text)
        prefs = {k: ManagedPref(**v) for k, v in d.pop("prefs", {}).items()}
        return cls(prefs=prefs, **d)


def state_path(profile: Profile) -> Path:
    return profile.path / STATE_DIR / STATE_FILE


def load_state(profile: Profile) -> State | None:
    p = state_path(profile)
    if not p.exists():
        return None
    try:
        return State.from_json(p.read_text("utf-8"))
    except (ValueError, TypeError, AttributeError) as exc:
        raise BrokenStateError(
            f"ZenTune's record of what it changed can't be read: {p}\n"
            "Nothing was changed. `zentune restore --backup latest` puts user.js and prefs.js back as they "
            "were before the last apply. Or delete that file and run `zentune restore`: it removes the block "
            "and lists the values that stay in prefs.js.") from exc


# ---- reading the profile ----------------------------------------------------------------

@dataclass
class ProfileView:
    """user.js and prefs.js as they would look if ZenTune had never been applied."""
    user_js_text: str               # user.js without ZenTune's block
    prefs_js_text: str
    user_js: dict[str, PrefValue]   # user.js prefs outside the block
    prefs_js: dict[str, PrefValue]  # user values in prefs.js
    block: dict[str, PrefValue]     # what the current block sets
    state: State | None
    restore_notes: list[str]
    parse_errors: list[str]


def read_profile(profile: Profile) -> ProfileView:
    user_path = profile.path / "user.js"
    prefs_path = profile.path / "prefs.js"
    user_text = read_text(user_path) if user_path.exists() else ""
    prefs_text = read_text(prefs_path) if prefs_path.exists() else ""
    state = load_state(profile)

    outside, block = split_block(user_text)
    reverted_prefs, notes = revert_prefs_js(prefs_text, state)
    if state is None and block:
        # Without the record, there is no telling what was there before.
        saved = PrefsFile.parse(prefs_text).values()
        notes = [f"{name}: still {format_value(value)} in prefs.js; ZenTune has no record of what it was before"
                 for name, value in block_prefs(block).items() if same_value(saved.get(name), value)]
    up = PrefsFile.parse(outside)
    pp = PrefsFile.parse(reverted_prefs)
    errors = [f"user.js {e}" for e in up.errors] + [f"prefs.js {e}" for e in pp.errors]
    return ProfileView(
        user_js_text=outside,
        prefs_js_text=reverted_prefs,
        user_js=up.values(),
        prefs_js=pp.values(),
        block=block_prefs(block),
        state=state,
        restore_notes=notes,
        parse_errors=errors,
    )


def check_record(view: ProfileView) -> None:
    """Refuses where the block and the record don't belong together, so that ZenTune's own values
    are never taken for the user's."""
    if view.block and view.state is None:
        raise BrokenStateError(
            "ZenTune's block is in user.js, but its record of what was there before is missing. "
            "Run `zentune restore` first: it removes the block and lists the values that stay in prefs.js.")
    if view.state and not view.block:
        left = [n for n, mp in view.state.prefs.items() if same_value(view.user_js.get(n), mp.target)]
        if left:
            raise BrokenBlockError(
                "user.js still has lines that ZenTune wrote, but not the lines that mark its block:\n"
                + "".join(f"  {format_statement(n, view.state.prefs[n].target)}\n" for n in left)
                + "Nothing was changed. Delete those lines and run this again. To keep them as your own, delete "
                f"{STATE_DIR}/{STATE_FILE} in the profile instead.")


def revert_prefs_js(prefs_text: str, state: State | None) -> tuple[str, list[str]]:
    """Put back the prefs.js entries ZenTune changed, where they still hold its value."""
    if not state:
        return prefs_text, []
    notes: list[str] = []
    text = prefs_text
    for name, mp in state.prefs.items():
        pf = PrefsFile.parse(text)
        current = [s for s in pf.statements if s.kind == "user_pref" and s.name == name]
        now = current[-1].value if current else None
        if same_value(now, mp.prefs_js_before):
            continue    # as it was: Zen hasn't started since, or it was put back already
        if now is not None and not same_value(now, mp.target):
            notes.append(f"{name}: left as {format_value(now)}; it was changed after ZenTune set it")
            continue
        if mp.prefs_js_before is None:
            if current:
                text = remove_statements(text, current)
        elif current:
            text = remove_statements(text, current[:-1])
            last = PrefsFile.parse(text).find(name)[-1]
            text = replace_statement(text, last, mp.prefs_js_before)
        else:
            # Zen never saved ZenTune's value (e.g. it equalled the default). Put the old one back.
            text = append_statement(text, name, mp.prefs_js_before)
    return text, notes


# ---- planning ----------------------------------------------------------------------

@dataclass
class Change:
    name: str
    target: PrefValue
    action: str        # set | same | keep-user-js | keep-about-config | locked | type-mismatch
    current: PrefValue | None
    source: str        # where the current value comes from
    note: str = ""

    @property
    def writes(self) -> bool:
        return self.action == "set"


@dataclass
class Plan:
    profile: Profile
    preset: Preset
    changes: list[Change]
    view: ProfileView
    override: bool

    @property
    def to_write(self) -> list[Change]:
        return [c for c in self.changes if c.writes]

    @property
    def conflicts(self) -> list[Change]:
        return [c for c in self.changes if c.action in ("keep-user-js", "keep-about-config")]


def effective_value(name: str, view: ProfileView) -> tuple[PrefValue | None, str]:
    if name in view.user_js:
        return view.user_js[name], "your user.js"
    if name in view.prefs_js:
        return view.prefs_js[name], "prefs.js (set in Settings or about:config)"
    d = zen_defaults().get(name)
    if d is not None:
        return d[0], f"Zen {zen_defaults_meta().get('zen', '?')} default"
    return None, "no default known"


def snapshot_platform() -> str:
    os_name = zen_defaults_meta().get("os", "").lower()
    return "windows" if "win" in os_name else "macos" if "darwin" in os_name or "mac" in os_name else "linux"


def plan(profile: Profile, preset: Preset, catalog: Catalog, *, override: bool = False,
         platform: str | None = None) -> Plan:
    view = read_profile(profile)
    check_record(view)
    defaults = zen_defaults()
    platform = platform or platform_key()
    meta = zen_defaults_meta()
    snapshot_ok = profile.last_version in (None, meta.get("zen")) and platform == snapshot_platform()
    changes: list[Change] = []
    for name, target in preset.prefs.items():
        current, source = effective_value(name, view)
        info = catalog.prefs.get(name)
        if info is not None and platform not in info.platforms:
            changes.append(Change(name, target, "other-platform", current, source,
                                  f"only applies on {', '.join(info.platforms)}"))
            continue
        d = defaults.get(name)
        if d is not None and d[1]:
            changes.append(Change(name, target, "locked", current, source, "locked by Zen; a user.js value has no effect"))
            continue
        if current is not None and value_type(current) != value_type(target):
            changes.append(Change(name, target, "type-mismatch", current, source,
                                  f"existing value is a {value_type(current)}, preset value is a {value_type(target)}"))
            continue
        if name in view.user_js and not same_value(current, target):
            if override:
                changes.append(Change(name, target, "set", current, source, "overrides your user.js line"))
            else:
                changes.append(Change(name, target, "keep-user-js", current, source,
                                      "your user.js sets it; kept (use --override to replace)"))
            continue
        if name in view.prefs_js and not same_value(current, target):
            if override:
                changes.append(Change(name, target, "set", current, source, "overrides your saved setting"))
            else:
                changes.append(Change(name, target, "keep-about-config", current, source,
                                      "you changed it in Settings/about:config; kept (use --override to replace)"))
            continue
        if same_value(current, target):
            if source.endswith("default") and not snapshot_ok:
                # The defaults snapshot is from another Zen version or OS; write it to be sure.
                changes.append(Change(name, target, "set", current, source,
                                      f"default was checked on Zen {meta.get('zen')} for {snapshot_platform()}; "
                                      "written to be sure"))
            else:
                changes.append(Change(name, target, "same", current, source, "already this value"))
        else:
            changes.append(Change(name, target, "set", current, source))
    return Plan(profile, preset, changes, view, override)


# ---- applying and restoring ----------------------------------------------------------------

def ensure_closed(profile: Profile) -> None:
    status = profile_lock_status(profile.path)
    if status.locked:
        raise ZenRunningError(
            f"Zen is using this profile ({status.detail}). Quit Zen completely and try again; "
            "Zen rewrites prefs.js when it exits, which would undo changes made now.")


def make_backup(profile: Profile, reason: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    base = profile.path / STATE_DIR / BACKUP_DIR
    dest = base / f"{stamp}-{reason}"
    n = 2
    while dest.exists():
        dest = base / f"{stamp}-{reason}-{n}"
        n += 1
    dest.mkdir(parents=True)
    copied = []
    for name in ("user.js", "prefs.js"):
        src = profile.path / name
        if src.exists():
            shutil.copy2(src, dest / name)
            copied.append(name)
    sp = state_path(profile)
    if sp.exists():
        shutil.copy2(sp, dest / STATE_FILE)
        copied.append(STATE_FILE)
    manifest = {
        "zentune_version": __version__,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reason": reason,
        "profile": str(profile.path),
        "files": copied,
    }
    # Last, and whole or not at all: a backup without it was cut off, and isn't used.
    write_text_atomic(dest / "manifest.json", json.dumps(manifest, indent=2) + "\n")
    return dest


def _is_whole(backup: Path) -> bool:
    try:
        files = json.loads((backup / "manifest.json").read_text("utf-8"))["files"]
        return all((backup / name).is_file() for name in files)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def list_backups(profile: Profile) -> list[Path]:
    base = profile.path / STATE_DIR / BACKUP_DIR
    if not base.is_dir():
        return []
    return sorted((p for p in base.iterdir() if _is_whole(p)), key=lambda p: p.name)


def backup_preset(backup: Path) -> str | None:
    """The preset that was applied when the backup was made."""
    try:
        return State.from_json((backup / STATE_FILE).read_text("utf-8")).preset
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def latest_backup(profile: Profile) -> Path | None:
    """The one made by the last apply. Each restore makes a backup too, of what it is about to
    undo, and copying that back would undo the restore."""
    made_by_apply = [b for b in list_backups(profile) if b.name.split("-", 2)[-1].startswith("apply-")]
    return made_by_apply[-1] if made_by_apply else None


@dataclass
class ApplyResult:
    backup: Path
    written: list[Change]
    user_js: Path


def apply(p: Plan, catalog: Catalog) -> ApplyResult:
    profile = p.profile
    ensure_closed(profile)
    # Re-plan from disk in case anything changed since the plan was shown.
    fresh = plan(profile, p.preset, catalog, override=p.override)
    if [asdict(c) for c in fresh.changes] != [asdict(c) for c in p.changes]:
        raise RuntimeError("the profile changed after the plan was made; run the command again")
    view = fresh.view
    backup = make_backup(profile, f"apply-{p.preset.key}")

    to_write = fresh.to_write
    nl = newline_style(view.user_js_text or view.prefs_js_text or "\n")
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    user_path = profile.path / "user.js"
    previously_created = bool(view.state and view.state.created_user_js)
    created_user_js = previously_created or not user_path.exists()

    if to_write:
        entries = [(c.name, c.target, catalog.prefs[c.name].summary) for c in to_write]
        block = render_block(fresh.preset, entries, nl, when)
        outside = view.user_js_text
        if outside and not outside.endswith(("\n", "\r")):
            outside += nl
        new_user = outside + (nl if outside.strip() else "") + block

    # The order matters: this can be cut off after any step (a full disk, a crash), and restore
    # has to work from there. So the old preset goes completely while the old state still
    # describes it, and the new block comes last, once the new state is saved.
    #
    # prefs.js goes back to its pre-ZenTune state first (this matters when switching
    # presets); user.js then sets the new values at Zen's next start.
    prefs_path = profile.path / "prefs.js"
    if view.state is not None and prefs_path.exists():
        write_text_atomic(prefs_path, view.prefs_js_text)

    if user_path.exists() and (view.block or not to_write):
        if not view.user_js_text.strip() and created_user_js:
            user_path.unlink()
        else:
            write_text_atomic(user_path, view.user_js_text)

    sp = state_path(profile)
    if to_write:
        state = State(
            preset=fresh.preset.key,
            scroll=fresh.preset.scroll,
            looks=list(fresh.preset.looks),
            applied_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            zentune_version=__version__,
            created_user_js=created_user_js,
            backup=backup.name,
            prefs={c.name: ManagedPref(c.target, view.prefs_js.get(c.name)) for c in to_write},
        )
        sp.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(sp, state.to_json())
        write_text_atomic(user_path, new_user)
    elif sp.exists():
        sp.unlink()
    return ApplyResult(backup, to_write, user_path)


@dataclass
class RestoreResult:
    backup: Path
    removed_block: bool
    reverted: list[str]
    notes: list[str]
    deleted_user_js: bool


def restore(profile: Profile) -> RestoreResult:
    """Remove ZenTune's block and put prefs.js back the way it was."""
    ensure_closed(profile)
    view = read_profile(profile)
    user_path = profile.path / "user.js"
    prefs_path = profile.path / "prefs.js"
    if view.state is None and not view.block:
        raise LookupError("ZenTune has not been applied to this profile; nothing to restore")
    if view.state is not None:
        check_record(view)
    backup = make_backup(profile, "restore")

    deleted = False
    if user_path.exists():
        if not view.user_js_text.strip() and view.state and view.state.created_user_js:
            user_path.unlink()
            deleted = True
        else:
            write_text_atomic(user_path, view.user_js_text)
    reverted: list[str] = []
    if view.state is not None:
        if prefs_path.exists():
            write_text_atomic(prefs_path, view.prefs_js_text)
        reverted = [n for n in view.state.prefs
                    if not any(note.startswith(n + ":") for note in view.restore_notes)]
        state_path(profile).unlink()
    return RestoreResult(backup, bool(view.block), reverted, view.restore_notes, deleted)


def restore_backup(profile: Profile, backup_dir: Path) -> Path:
    """Copy a backup's files back verbatim. The current files are backed up first."""
    ensure_closed(profile)
    manifest = json.loads((backup_dir / "manifest.json").read_text("utf-8"))
    safety = make_backup(profile, "before-backup-restore")
    try:
        state = load_state(profile)
    except BrokenStateError:
        state = None
    files = set(manifest.get("files", []))
    for name in ("user.js", "prefs.js"):
        target = profile.path / name
        if name in files:
            shutil.copy2(backup_dir / name, target)
        elif name == "user.js" and target.exists():
            target.unlink()  # there was no user.js when the backup was taken
        elif name == "prefs.js" and target.exists():
            # There was none: a profile Zen had not been used with yet. It has settings of its
            # own by now, so only ZenTune's values go.
            write_text_atomic(target, revert_prefs_js(read_text(target), state)[0])
    sp = state_path(profile)
    if STATE_FILE in files:
        sp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(backup_dir / STATE_FILE, sp)
    elif sp.exists():
        sp.unlink()
    return safety


# ---- status ----------------------------------------------------------------------------

@dataclass
class Status:
    state: State | None
    block: dict[str, PrefValue]
    pending: list[str]     # managed prefs Zen has not picked up yet (not started since apply)
    drift: list[str]       # managed prefs whose prefs.js value no longer matches


def status(profile: Profile) -> Status:
    view = read_profile(profile)
    pending, drift = [], []
    if view.state:
        current = PrefsFile.load(profile.path / "prefs.js").values()
        for name, mp in view.state.prefs.items():
            if name not in current:
                d = zen_defaults().get(name)
                if not (d and same_value(d[0], mp.target)):
                    pending.append(name)
            elif same_value(current[name], mp.prefs_js_before):
                pending.append(name)
            elif not same_value(current[name], mp.target):
                drift.append(name)
    return Status(view.state, view.block, pending, drift)
