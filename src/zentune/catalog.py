"""The preference catalogue and presets, loaded from data/catalog.toml.

Every pref ZenTune can write is described there with its purpose, its Zen default
on the build it was checked against, the tradeoff, and the evidence for it. Prefs
that were studied and rejected are kept too, so the reasoning stays visible.
"""

from __future__ import annotations

import gzip
import json
import tomllib
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources

from .prefsfile import PrefValue, value_type

PRESET_ORDER = ("balanced", "lightweight", "performance")


@dataclass(frozen=True)
class PrefInfo:
    name: str
    type: str
    area: str
    status: str                    # "included", "feel" (scroll feel), "look" or "rejected"
    summary: str
    default: PrefValue | None
    why: str
    tradeoff: str = ""
    risk: str = "low"
    platforms: tuple[str, ...] = ("windows", "macos", "linux")
    evidence: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class Preset:
    key: str
    title: str
    summary: str
    description: str
    prefs: dict[str, PrefValue] = field(default_factory=dict)
    scroll: str | None = None      # the scroll feel combined into this preset, if any
    looks: tuple[str, ...] = ()    # the looks combined into this preset


@dataclass(frozen=True)
class ScrollFeel:
    """How the mouse wheel scrolls: taste, not speed. Applied on top of a preset."""
    key: str
    title: str
    summary: str
    description: str
    prefs: dict[str, PrefValue] = field(default_factory=dict)


@dataclass(frozen=True)
class Look:
    """How Zen looks: taste, not speed. Any number can be applied on top of a preset."""
    key: str
    title: str
    summary: str
    description: str
    prefs: dict[str, PrefValue] = field(default_factory=dict)


@dataclass(frozen=True)
class Catalog:
    verified_on: str
    zen_version: str
    prefs: dict[str, PrefInfo]
    presets: dict[str, Preset]
    security: dict[str, str] = field(default_factory=dict)  # protective prefs the audit watches
    scroll_feels: dict[str, ScrollFeel] = field(default_factory=dict)
    looks: dict[str, Look] = field(default_factory=dict)

    def preset(self, key: str, scroll: str | None = None, looks: tuple[str, ...] | list[str] = ()) -> Preset:
        """A preset, with a scroll feel and any looks added on top."""
        try:
            base = self.presets[key]
        except KeyError:
            raise KeyError(f"unknown preset {key!r}; choose one of: {', '.join(self.presets)}") from None
        feel = None
        if scroll and scroll != "zen":
            try:
                feel = self.scroll_feels[scroll]
            except KeyError:
                raise KeyError(f"unknown scroll feel {scroll!r}; choose one of: zen, {', '.join(self.scroll_feels)}") from None
        chosen: list[Look] = []
        for name in looks:
            if name == "zen":
                continue
            look = self.looks.get(name)
            if look is None:
                raise KeyError(f"unknown look {name!r}; choose from: {', '.join(self.looks)}")
            if look not in chosen:
                chosen.append(look)
        if feel is None and not chosen:
            return base
        prefs = dict(base.prefs)
        if feel:
            prefs.update(feel.prefs)
        for look in chosen:
            for name, value in look.prefs.items():
                if name in prefs and prefs[name] != value:
                    raise ValueError(f"the {look.key} look sets {name} to {value!r}, which clashes with another choice")
                prefs[name] = value
        title = base.title
        if feel:
            title += f", {feel.title} scrolling"
        if chosen:
            title += ", look: " + ", ".join(l.key for l in chosen)
        return Preset(key=base.key, title=title, summary=base.summary, description=base.description,
                      prefs=prefs, scroll=feel.key if feel else None, looks=tuple(l.key for l in chosen))


@lru_cache(maxsize=1)
def load() -> Catalog:
    raw = tomllib.loads(resources.files("zentune.data").joinpath("catalog.toml").read_text("utf-8"))
    return parse(raw)


def parse(raw: dict) -> Catalog:
    meta = raw.get("meta", {})
    prefs: dict[str, PrefInfo] = {}
    for name, p in raw.get("prefs", {}).items():
        prefs[name] = PrefInfo(
            name=name,
            type=p["type"],
            area=p["area"],
            status=p.get("status", "included"),
            summary=p["summary"],
            default=p.get("default"),
            why=p["why"],
            tradeoff=p.get("tradeoff", ""),
            risk=p.get("risk", "low"),
            platforms=tuple(p.get("platforms", ("windows", "macos", "linux"))),
            evidence=p.get("evidence", ""),
            sources=tuple(p.get("sources", ())),
        )
    presets: dict[str, Preset] = {}
    for key in raw.get("presets", {}):
        pr = raw["presets"][key]
        presets[key] = Preset(key=key, title=pr["title"], summary=pr["summary"],
                              description=pr.get("description", ""), prefs=dict(pr.get("prefs", {})))
    feels: dict[str, ScrollFeel] = {}
    for key, fr in raw.get("scroll", {}).items():
        feels[key] = ScrollFeel(key=key, title=fr["title"], summary=fr["summary"],
                                description=fr.get("description", ""), prefs=dict(fr.get("prefs", {})))
    looks: dict[str, Look] = {}
    for key, lr in raw.get("look", {}).items():
        looks[key] = Look(key=key, title=lr["title"], summary=lr["summary"],
                          description=lr.get("description", ""), prefs=dict(lr.get("prefs", {})))
    cat = Catalog(meta.get("verified_on", ""), meta.get("zen_version", ""), prefs, presets,
                  dict(raw.get("security", {})), feels, looks)
    validate(cat)
    return cat


def validate(cat: Catalog) -> None:
    """Fail loudly on a catalogue mistake rather than writing a bad pref."""
    problems = []
    for name, info in cat.prefs.items():
        if info.type not in ("bool", "int", "string"):
            problems.append(f"{name}: unknown type {info.type!r}")
        if info.default is not None and value_type(info.default) != info.type:
            problems.append(f"{name}: default {info.default!r} is not a {info.type}")
        if info.status not in ("included", "feel", "look", "rejected"):
            problems.append(f"{name}: unknown status {info.status!r}")
    for key, preset in cat.presets.items():
        for name, value in preset.prefs.items():
            info = cat.prefs.get(name)
            if info is None:
                problems.append(f"preset {key}: {name} is not documented in the catalogue")
                continue
            if info.status != "included":
                problems.append(f"preset {key}: {name} is marked {info.status}")
            if value_type(value) != info.type:
                problems.append(f"preset {key}: {name} = {value!r} is not a {info.type}")
    preset_prefs = {n for pr in cat.presets.values() for n in pr.prefs}
    for key, feel in cat.scroll_feels.items():
        if key == "zen":
            problems.append("scroll feel 'zen' is reserved for Zen's own scrolling")
        for name, value in feel.prefs.items():
            info = cat.prefs.get(name)
            if info is None:
                problems.append(f"scroll feel {key}: {name} is not documented in the catalogue")
                continue
            if info.status != "feel":
                problems.append(f"scroll feel {key}: {name} is marked {info.status}, not feel")
            if value_type(value) != info.type:
                problems.append(f"scroll feel {key}: {name} = {value!r} is not a {info.type}")
            if name in preset_prefs:
                problems.append(f"scroll feel {key}: {name} is also set by a preset")
    for key, look in cat.looks.items():
        if key == "zen":
            problems.append("look 'zen' is reserved for Zen's own look")
        if not look.prefs:
            problems.append(f"look {key}: sets nothing")
        for name, value in look.prefs.items():
            info = cat.prefs.get(name)
            if info is None:
                problems.append(f"look {key}: {name} is not documented in the catalogue")
                continue
            if info.status != "look":
                problems.append(f"look {key}: {name} is marked {info.status}, not look")
            if value_type(value) != info.type:
                problems.append(f"look {key}: {name} = {value!r} is not a {info.type}")
            if name in preset_prefs:
                problems.append(f"look {key}: {name} is also set by a preset")
    for a in cat.looks.values():   # looks must combine freely
        for b in cat.looks.values():
            for name in set(a.prefs) & set(b.prefs):
                if a.prefs[name] != b.prefs[name]:
                    problems.append(f"looks {a.key} and {b.key} set {name} differently")
    if problems:
        raise ValueError("catalog.toml is invalid:\n  " + "\n  ".join(problems))


@lru_cache(maxsize=1)
def zen_defaults() -> dict[str, tuple[PrefValue, bool]]:
    """Default values (and locked flags) of every pref in the Zen build the catalogue
    was checked against, as dumped from the running browser by `zentune bench defaults`."""
    data = resources.files("zentune.data").joinpath("zen-defaults.json.gz").read_bytes()
    raw = json.loads(gzip.decompress(data))
    return {k: (v[0], bool(v[1])) for k, v in raw["prefs"].items()}


def zen_defaults_meta() -> dict:
    data = resources.files("zentune.data").joinpath("zen-defaults.json.gz").read_bytes()
    return json.loads(gzip.decompress(data)).get("meta", {})
