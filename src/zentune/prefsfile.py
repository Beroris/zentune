"""Read and edit Gecko preference files (prefs.js, user.js) without disturbing them.

The grammar follows Gecko's own pref parser (modules/libpref/parser):

    pref("name", value);            default pref (only in app defaults)
    sticky_pref("name", value);
    user_pref("name", value);       what prefs.js and user.js contain
    pref("name", value, locked);    optional attributes: locked, sticky

Values are ``true``/``false``, integers (optionally signed) or strings in single
or double quotes. Comments may be ``// ...``, ``# ...`` or ``/* ... */``.

Every parsed statement keeps its byte span, so a single statement can be removed
or replaced while everything else in the file stays exactly as it was.
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Union

PrefValue = Union[bool, int, str]

_KINDS = ("user_pref", "sticky_pref", "pref")
_IDENT = re.compile(r"[A-Za-z_]+")
_INT = re.compile(r"[+-]?\d+")


class PrefsParseError(ValueError):
    pass


@dataclass(frozen=True)
class Statement:
    kind: str           # user_pref, pref or sticky_pref
    name: str
    value: PrefValue
    start: int          # offset of the first character of the statement
    end: int            # offset just past the terminating ';'
    attrs: tuple = ()   # e.g. ("locked",)


@dataclass
class PrefsFile:
    text: str
    statements: list[Statement]
    errors: list[str]

    @classmethod
    def parse(cls, text: str) -> "PrefsFile":
        statements, errors = _parse(text)
        return cls(text, statements, errors)

    @classmethod
    def load(cls, path: Path) -> "PrefsFile":
        if not path.exists():
            return cls("", [], [])
        return cls.parse(read_text(path))

    def values(self, kind: str = "user_pref") -> dict[str, PrefValue]:
        """Name -> value; when a pref appears twice the last one wins, as in Gecko."""
        out: dict[str, PrefValue] = {}
        for st in self.statements:
            if st.kind == kind:
                out[st.name] = st.value
        return out

    def find(self, name: str) -> list[Statement]:
        return [st for st in self.statements if st.name == name]


# ---- values -------------------------------------------------------------------

def value_type(value: PrefValue) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    return "string"


def same_value(a: PrefValue | None, b: PrefValue | None) -> bool:
    """Equality that does not treat True and 1 as the same pref value."""
    if a is None or b is None:
        return a is b
    return value_type(a) == value_type(b) and a == b


def format_value(value: PrefValue) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    escaped = (value.replace("\\", "\\\\").replace('"', '\\"')
               .replace("\n", "\\n").replace("\r", "\\r"))
    return f'"{escaped}"'


def format_statement(name: str, value: PrefValue, kind: str = "user_pref") -> str:
    return f"{kind}({format_value(name)}, {format_value(value)});"


# ---- editing --------------------------------------------------------------------

def remove_statements(text: str, statements: Iterable[Statement]) -> str:
    """Remove statements; a statement alone on its line takes its line with it."""
    spans = sorted(((s.start, s.end) for s in statements), reverse=True)
    for start, end in spans:
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", end)
        line_end = len(text) if line_end == -1 else line_end + 1
        before = text[line_start:start]
        after = text[end:line_end]
        if before.strip() == "" and after.strip() == "":
            text = text[:line_start] + text[line_end:]
        else:
            text = text[:start] + text[end:]
    return text


def replace_statement(text: str, statement: Statement, new_value: PrefValue) -> str:
    replacement = format_statement(statement.name, new_value, statement.kind)
    return text[:statement.start] + replacement + text[statement.end:]


def newline_style(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def append_statement(text: str, name: str, value: PrefValue) -> str:
    nl = newline_style(text)
    if text and not text.endswith(("\n", "\r")):
        text += nl
    return text + format_statement(name, value) + nl


# ---- files ----------------------------------------------------------------------

def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    # Gecko reads pref files as UTF-8; keep going on stray bytes instead of failing.
    return data.decode("utf-8", errors="surrogateescape")


def write_text_atomic(path: Path, text: str) -> None:
    """Write via a temp file in the same folder, then swap it in."""
    data = text.encode("utf-8", errors="surrogateescape")
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".zentune-tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---- parser ---------------------------------------------------------------------

def _parse(text: str) -> tuple[list[Statement], list[str]]:
    statements: list[Statement] = []
    errors: list[str] = []
    i, n = 0, len(text)
    while i < n:
        i = _skip_ws_and_comments(text, i)
        if i >= n:
            break
        m = _IDENT.match(text, i)
        if not m or m.group(0) not in _KINDS:
            # Gecko stops at a syntax error; we skip to the next ';' and carry on so a
            # single bad line does not hide the rest of the file from the audit.
            line = text.count("\n", 0, i) + 1
            errors.append(f"line {line}: unexpected text {text[i:i + 30]!r}")
            i = _skip_past(text, i, ";")
            continue
        start, kind = i, m.group(0)
        try:
            i = _expect(text, m.end(), "(")
            name, i = _read_string(text, i)
            i = _expect(text, i, ",")
            value, i = _read_value(text, i)
            attrs: list[str] = []
            j = _skip_ws_and_comments(text, i)
            while j < n and text[j] == ",":
                j = _skip_ws_and_comments(text, j + 1)
                am = _IDENT.match(text, j)
                if not am:
                    raise PrefsParseError("expected attribute")
                attrs.append(am.group(0))
                j = _skip_ws_and_comments(text, am.end())
            i = _expect(text, j, ")")
            i = _expect(text, i, ";")
        except PrefsParseError as exc:
            line = text.count("\n", 0, start) + 1
            errors.append(f"line {line}: {exc}")
            i = _skip_past(text, start, ";")
            continue
        statements.append(Statement(kind, name, value, start, i, tuple(attrs)))
    return statements, errors


def _skip_past(text: str, i: int, ch: str) -> int:
    j = text.find(ch, i)
    return len(text) if j == -1 else j + 1


def _skip_ws_and_comments(text: str, i: int) -> int:
    n = len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n\f\v\ufeff":
            i += 1
        elif text.startswith("//", i) or c == "#":
            j = text.find("\n", i)
            i = n if j == -1 else j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j == -1 else j + 2
        else:
            break
    return i


def _expect(text: str, i: int, ch: str) -> int:
    i = _skip_ws_and_comments(text, i)
    if i >= len(text) or text[i] != ch:
        got = text[i:i + 10] if i < len(text) else "end of file"
        raise PrefsParseError(f"expected {ch!r}, found {got!r}")
    return i + 1


def _read_value(text: str, i: int) -> tuple[PrefValue, int]:
    i = _skip_ws_and_comments(text, i)
    if i < len(text) and text[i] in "\"'":
        return _read_string(text, i)
    if text.startswith("true", i):
        return True, i + 4
    if text.startswith("false", i):
        return False, i + 5
    m = _INT.match(text, i)
    if m:
        return int(m.group(0)), m.end()
    raise PrefsParseError(f"bad value {text[i:i + 15]!r}")


def _read_string(text: str, i: int) -> tuple[str, int]:
    i = _skip_ws_and_comments(text, i)
    if i >= len(text) or text[i] not in "\"'":
        raise PrefsParseError("expected a quoted string")
    quote = text[i]
    i += 1
    out: list[str] = []
    n = len(text)
    while i < n:
        c = text[i]
        if c == quote:
            return "".join(out), i + 1
        if c == "\\":
            i += 1
            if i >= n:
                break
            e = text[i]
            if e == "n":
                out.append("\n")
            elif e == "r":
                out.append("\r")
            elif e == "x" and i + 2 < n:
                out.append(chr(int(text[i + 1:i + 3], 16)))
                i += 2
            elif e == "u" and i + 4 < n:
                code = int(text[i + 1:i + 5], 16)
                i += 4
                # Join UTF-16 surrogate pairs written as two \u escapes.
                if 0xD800 <= code < 0xDC00 and text.startswith("\\u", i + 1):
                    low = int(text[i + 3:i + 7], 16)
                    if 0xDC00 <= low < 0xE000:
                        code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00)
                        i += 6
                out.append(chr(code))
            else:
                out.append(e)
            i += 1
        else:
            out.append(c)
            i += 1
    raise PrefsParseError("unterminated string")
