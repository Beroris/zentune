"""Find Zen Browser profiles and tell whether Zen is using one right now."""

from __future__ import annotations

import configparser
import errno
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Profile:
    name: str
    path: Path
    root: Path                     # the folder that holds profiles.ini
    is_default: bool = False       # Default=1 in [ProfileN]
    install_default: bool = False  # the profile an installed Zen opens by default
    last_version: str | None = None

    @property
    def label(self) -> str:
        return f"{self.name} ({self.path.name})"


def platform_key() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def candidate_roots() -> list[Path]:
    """Folders that may contain Zen's profiles.ini, most likely first."""
    home = Path.home()
    key = platform_key()
    roots: list[Path] = []
    if key == "windows":
        appdata = os.environ.get("APPDATA")
        if appdata:
            roots.append(Path(appdata) / "zen")
    elif key == "macos":
        roots.append(home / "Library" / "Application Support" / "zen")
    else:
        xdg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        roots += [
            home / ".zen",
            xdg / "zen",
            # Flatpak keeps the app's home folder under ~/.var/app/<id>.
            home / ".var" / "app" / "app.zen_browser.zen" / ".zen",
            home / ".var" / "app" / "app.zen_browser.zen" / "config" / "zen",
        ]
    seen: set[str] = set()
    unique = []
    for r in roots:
        k = os.path.normcase(str(r))
        if k not in seen:
            seen.add(k)
            unique.append(r)
    return unique


def read_last_version(profile_dir: Path) -> str | None:
    """The Zen version that last opened this profile, from compatibility.ini."""
    ini = profile_dir / "compatibility.ini"
    if not ini.exists():
        return None
    try:
        text = ini.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"^LastVersion=([^_\r\n]+)", text, re.M)
    return m.group(1) if m else None


def _read_ini(path: Path) -> configparser.ConfigParser:
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str  # keys are case-sensitive in profiles.ini
    cp.read(path, encoding="utf-8")
    return cp


def profiles_in_root(root: Path) -> list[Profile]:
    ini = root / "profiles.ini"
    if not ini.exists():
        return []
    cp = _read_ini(ini)
    install_defaults: set[str] = set()
    for section in cp.sections():
        if section.startswith("Install") and cp.has_option(section, "Default"):
            install_defaults.add(os.path.normcase(str((root / cp.get(section, "Default")).resolve())))
    installs = root / "installs.ini"
    if installs.exists():
        icp = _read_ini(installs)
        for section in icp.sections():
            if icp.has_option(section, "Default"):
                install_defaults.add(os.path.normcase(str((root / icp.get(section, "Default")).resolve())))

    found: list[Profile] = []
    for section in cp.sections():
        if not section.startswith("Profile") or not cp.has_option(section, "Path"):
            continue
        raw = cp.get(section, "Path")
        relative = cp.get(section, "IsRelative", fallback="1") == "1"
        path = (root / raw) if relative else Path(raw)
        path = path.resolve()
        found.append(Profile(
            name=cp.get(section, "Name", fallback=path.name),
            path=path,
            root=root,
            is_default=cp.get(section, "Default", fallback="0") == "1",
            install_default=os.path.normcase(str(path)) in install_defaults,
            last_version=read_last_version(path),
        ))
    return found


def discover(extra_roots: list[Path] | None = None) -> list[Profile]:
    profiles: list[Profile] = []
    for root in (extra_roots or []) + candidate_roots():
        profiles.extend(profiles_in_root(root))
    return profiles


def profile_from_path(path: Path) -> Profile:
    path = path.expanduser().resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"profile folder not found: {path}")
    if not (path / "prefs.js").exists() and not (path / "times.json").exists():
        raise FileNotFoundError(f"{path} does not look like a browser profile (no prefs.js or times.json)")
    for p in discover([path.parent.parent]):
        if os.path.normcase(str(p.path)) == os.path.normcase(str(path)):
            return p
    return Profile(name=path.name, path=path, root=path.parent, last_version=read_last_version(path))


def pick(profiles: list[Profile], selector: str) -> Profile:
    """Find a profile by path, folder name or profile name."""
    p = Path(selector).expanduser()
    if p.is_dir():
        return profile_from_path(p)
    matches = [x for x in profiles
               if selector in (x.name, x.path.name) or x.path.name.split(".", 1)[-1] == selector]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise LookupError(f"no profile matches {selector!r}; run `zentune profiles` to list them")
    raise LookupError(f"{selector!r} matches several profiles; pass the folder path instead")


def default_profile(profiles: list[Profile]) -> Profile | None:
    for attr in ("install_default", "is_default"):
        hits = [p for p in profiles if getattr(p, attr)]
        if len(hits) == 1:
            return hits[0]
    return profiles[0] if len(profiles) == 1 else None


# ---- is Zen using this profile? ------------------------------------------------------

@dataclass
class LockStatus:
    locked: bool
    detail: str
    evidence: list[str] = field(default_factory=list)


def profile_lock_status(profile_dir: Path) -> LockStatus:
    """Check the lock Gecko holds on a profile while it is open.

    Windows: ``parent.lock`` is opened without sharing, so opening it fails while Zen
    runs. Linux/macOS: ``.parentlock`` carries an fcntl lock, and Linux also has a
    ``lock`` symlink naming the owner's PID.
    """
    if platform_key() == "windows":
        lock = profile_dir / "parent.lock"
        if not lock.exists():
            return LockStatus(False, "no parent.lock")
        try:
            with open(lock, "rb"):
                pass
        except PermissionError:
            return LockStatus(True, "parent.lock is held by a running Zen")
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EBUSY):
                return LockStatus(True, "parent.lock is held by a running Zen")
            return LockStatus(True, f"cannot check parent.lock ({exc}); assuming Zen is running")
        return LockStatus(False, "parent.lock is stale (not held)")

    evidence: list[str] = []
    link = profile_dir / "lock"
    if link.is_symlink():
        target = os.readlink(link)
        m = re.search(r"\+(\d+)$", target)
        if m and _pid_alive(int(m.group(1))):
            evidence.append(f"lock symlink points at running PID {m.group(1)}")
    parentlock = profile_dir / ".parentlock"
    if parentlock.exists():
        try:
            import fcntl
            with open(parentlock, "r+b") as fh:
                try:
                    fcntl.lockf(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    evidence.append(".parentlock is locked")
                else:
                    fcntl.lockf(fh, fcntl.LOCK_UN)
        except OSError as exc:
            evidence.append(f"cannot open .parentlock ({exc})")
    if evidence:
        return LockStatus(True, "; ".join(evidence), evidence)
    return LockStatus(False, "profile lock is free")


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def running_zen_processes() -> list[str]:
    """Names/PIDs of running Zen processes, as a second, profile-independent signal."""
    try:
        if platform_key() == "windows":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq zen.exe", "/FO", "CSV", "/NH"],
                                 capture_output=True, text=True, timeout=15).stdout
            return [line.split(",")[1].strip('"') for line in out.splitlines()
                    if line.lower().startswith('"zen.exe"')]
        out = subprocess.run(["ps", "-A", "-o", "pid=,comm="], capture_output=True, text=True,
                             timeout=15).stdout
        pids = []
        for line in out.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and os.path.basename(parts[1]).lower() in ("zen", "zen-bin", "zen-browser"):
                pids.append(parts[0])
        return pids
    except (OSError, subprocess.SubprocessError):
        return []
