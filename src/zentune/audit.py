"""Inspect a profile's user.js and saved prefs against the Zen defaults snapshot."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field

from .catalog import Catalog, zen_defaults, zen_defaults_meta
from .engine import read_profile
from .prefsfile import PrefsFile, PrefValue, read_text, same_value, value_type
from .profiles import Profile


@dataclass
class Finding:
    pref: str
    kind: str          # security | type-mismatch | locked | unknown | redundant | duplicate | catalog
    value: PrefValue | None
    detail: str


@dataclass
class AuditReport:
    profile: Profile
    defaults_version: str
    user_js_count: int
    prefs_js_count: int
    findings: list[Finding] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)
    block: dict[str, PrefValue] = field(default_factory=dict)
    blockers: list[dict] = field(default_factory=list)   # content blockers installed in the profile

    def by_kind(self, kind: str) -> list[Finding]:
        return [f for f in self.findings if f.kind == kind]


# Content blockers by add-on ID. uBlock Origin is the one ZenTune benchmarks and recommends.
UBLOCK_ORIGIN = "uBlock0@raymondhill.net"
UBLOCK_ORIGIN_URL = "https://addons.mozilla.org/firefox/addon/ublock-origin/"
KNOWN_BLOCKERS = {
    UBLOCK_ORIGIN: "uBlock Origin",
    "uBOLite@raymondhill.net": "uBlock Origin Lite",
    "adguardadblocker@adguard.com": "AdGuard AdBlocker",
    "{d10d0bf8-f5b5-c8b4-a8b2-2b9879e08c5d}": "Adblock Plus",
    "jid1-NIfFY2CA8fy1tg@jetpack": "AdBlock",
    "firefox@ghostery.com": "Ghostery",
}


def content_blockers(profile: Profile) -> list[dict]:
    """Known content blockers in the profile's extensions.json, active or not."""
    path = profile.path / "extensions.json"
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return []
    found = []
    for addon in data.get("addons", []):
        name = KNOWN_BLOCKERS.get(addon.get("id", ""))
        if name and addon.get("type", "extension") == "extension":
            found.append({"id": addon["id"], "name": name, "version": addon.get("version", "?"),
                          "active": bool(addon.get("active")) and not addon.get("userDisabled")})
    return found


ORDER = ("security", "type-mismatch", "locked", "duplicate", "catalog", "unknown", "redundant")


def audit(profile: Profile, catalog: Catalog) -> AuditReport:
    security = catalog.security
    view = read_profile(profile)
    defaults = zen_defaults()
    meta = zen_defaults_meta()
    report = AuditReport(profile, meta.get("zen", "?"), len(view.user_js), len(view.prefs_js),
                         parse_errors=view.parse_errors, block=view.block, blockers=content_blockers(profile))

    user_path = profile.path / "user.js"
    if user_path.exists():
        from .engine import split_block
        outside, _ = split_block(read_text(user_path))
        counts = Counter(s.name for s in PrefsFile.parse(outside).statements if s.kind == "user_pref")
        for name, n in sorted(counts.items()):
            if n > 1:
                report.findings.append(Finding(name, "duplicate", view.user_js[name],
                                               f"set {n} times in user.js; the last one wins"))

    for name, value in sorted(view.user_js.items()):
        d = defaults.get(name)
        info = catalog.prefs.get(name)
        if name in security and (d is None or not same_value(value, d[0])):
            default_text = "no default" if d is None else f"Zen default {d[0]!r}"
            report.findings.append(Finding(name, "security", value, f"{security[name]} ({default_text})"))
        if d is None:
            report.findings.append(Finding(name, "unknown", value,
                                           f"not defined in Zen {report.defaults_version}: obsolete, misspelled, "
                                           "or a pref Zen only reads without a default"))
            continue
        default, locked = d
        if locked:
            report.findings.append(Finding(name, "locked", value, "locked by Zen, so this line has no effect"))
        elif value_type(value) != value_type(default):
            report.findings.append(Finding(name, "type-mismatch", value,
                                           f"Zen's default is a {value_type(default)} ({default!r}); "
                                           "Gecko rejects a user value of a different type"))
        elif same_value(value, default):
            report.findings.append(Finding(name, "redundant", value, "same as Zen's default"))
        if info is not None and info.status == "rejected":
            report.findings.append(Finding(name, "catalog", value, f"ZenTune studied and rejected this: {info.summary}"))
    report.findings.sort(key=lambda f: (ORDER.index(f.kind), f.pref))
    return report
