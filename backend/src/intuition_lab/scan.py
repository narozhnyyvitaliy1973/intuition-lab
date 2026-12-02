# il-scan: ignore-file
"""Repository safety scanner: forbidden files, credential/address patterns, deny-list strings,
and `.gitignore` sanity. Works without Git by approximating `.gitignore` matching. Reports file,
line and rule id only - never the matched text.

Files that `.gitignore` covers (for example `.env.local`, `data/`, `_reference/`) are not
publishable and are therefore not scanned.
"""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

IGNORE_MARKER = "il-scan: ignore-file"
MAX_FILE_BYTES = 1_000_000

SKIP_DIRS = frozenset(
    {
        ".git", "node_modules", ".venv", "venv", "dist", "build", "coverage", "__pycache__",
        ".pytest_cache", ".mypy_cache", ".ruff_cache", ".hypothesis", ".vite",
    }
)
TEXT_SUFFIXES = frozenset(
    {
        ".py", ".md", ".json", ".yml", ".yaml", ".toml", ".txt", ".ts", ".tsx", ".vue", ".js",
        ".mjs", ".css", ".html", ".ps1", ".sh", ".ini", ".cfg", ".sql", ".example", ".ino",
        ".cpp", ".h",
    }
)
FORBIDDEN_SUFFIXES = frozenset({".pem", ".key", ".pfx", ".db", ".sqlite", ".sqlite3"})
PLACEHOLDER_WORDS = ("changeme", "placeholder", "example", "your_", "xxx", "redacted", "todo")

_PRIVATE_IPV4 = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)
# host names like `printer.local`; `.env.local` (preceded by a dot) is a file name, not a host
_LOCAL_HOST = re.compile(r"(?<![.\w-])[A-Za-z0-9-]+\.local\b")
_MAC = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
_CREDENTIAL = re.compile(
    r"\b(password|passwd|pwd|secret|api[_-]?key|ssid)\b"
    r"""['"]?\s*[:=]\s*['"]?([^\s'"<>{}$%,;)]+)""",
    re.IGNORECASE,
)
_GITIGNORE_REQUIRED = ("_reference/", "data/", ".env", "*.db")
_KIRO_IGNORED = re.compile(r"^\s*!?/?\.kiro(/|\s|$)")


@dataclass(frozen=True, slots=True)
class Finding:
    path: str
    line: int
    rule: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.rule}"


class GitIgnore:
    """Small approximation of gitignore matching: the last matching pattern wins."""

    def __init__(self, patterns: Iterable[str]) -> None:
        self._rules: list[tuple[str, bool]] = []
        for raw in patterns:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            negated = line.startswith("!")
            self._rules.append((line[1:] if negated else line, negated))

    @classmethod
    def from_file(cls, path: Path) -> GitIgnore:
        if not path.is_file():
            return cls([])
        return cls(path.read_text(encoding="utf-8", errors="ignore").splitlines())

    @staticmethod
    def _match(pattern: str, rel: str) -> bool:
        parts = rel.split("/")
        anchored = pattern.startswith("/")
        pattern = pattern.lstrip("/")
        if pattern.endswith("/"):
            name = pattern.rstrip("/")
            return any(fnmatch.fnmatchcase(part, name) for part in parts[:-1])
        if "/" in pattern or anchored:
            return fnmatch.fnmatchcase(rel, pattern)
        return any(fnmatch.fnmatchcase(part, pattern) for part in parts)

    def is_ignored(self, rel: str) -> bool:
        ignored = False
        for pattern, negated in self._rules:
            if self._match(pattern, rel):
                ignored = not negated
        return ignored


def _iter_files(root: Path) -> Iterator[Path]:
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
            continue
        if path.is_file():
            yield path


def _read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None


def _is_placeholder(value: str) -> bool:
    """Prose ("password: the owner ...") and placeholders are not credential findings.

    A value counts as a possible secret if it has at least 6 characters and contains a digit,
    an uppercase letter or a symbol. The owner's private deny-list covers exact known secrets.
    """
    lowered = value.lower()
    if len(value) < 6 or any(word in lowered for word in PLACEHOLDER_WORDS):
        return True
    return value.isalpha() and value.islower()


def load_denylist(path: Path | None) -> list[str]:
    if path is None or not path.is_file():
        return []
    entries = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    return [e.strip().lower() for e in entries if e.strip() and not e.startswith("#")]


def scan_gitignore(root: Path) -> list[Finding]:
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return [Finding(".gitignore", 0, "GI001-missing-gitignore")]
    lines = gitignore.read_text(encoding="utf-8", errors="ignore").splitlines()
    present = {line.strip() for line in lines}
    findings = [
        Finding(".gitignore", 0, "GI002-required-rule-missing")
        for required in _GITIGNORE_REQUIRED
        if required not in present
    ]
    for number, line in enumerate(lines, start=1):
        if not line.lstrip().startswith("#") and _KIRO_IGNORED.match(line):
            findings.append(Finding(".gitignore", number, "GI003-kiro-directory-ignored"))
    return findings


def scan_tree(root: Path, denylist: Iterable[str] = ()) -> list[Finding]:
    """Scan every file that `.gitignore` does not cover."""
    deny = [d.lower() for d in denylist]
    ignore = GitIgnore.from_file(root / ".gitignore")
    findings: list[Finding] = []
    for path in _iter_files(root):
        rel = path.relative_to(root).as_posix()
        if ignore.is_ignored(rel):
            continue
        name = path.name.lower()
        suffix = path.suffix.lower()
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            findings.append(Finding(rel, 0, "F001-env-file-not-ignored"))
        if suffix in FORBIDDEN_SUFFIXES or name.startswith(("id_rsa", "id_ed25519")):
            findings.append(Finding(rel, 0, "F002-forbidden-file-not-ignored"))
        if (suffix == ".ino" or name.startswith("sketch_")) and not rel.startswith(
            "hardware/firmware/"
        ):
            findings.append(Finding(rel, 0, "F003-firmware-source-outside-hardware-dir"))

        if suffix not in TEXT_SUFFIXES:
            continue
        text = _read_text(path)
        if text is None:
            continue
        lines = text.splitlines()
        if IGNORE_MARKER in "\n".join(lines[:10]):
            continue
        for number, line in enumerate(lines, start=1):
            if _PRIVATE_IPV4.search(line):
                findings.append(Finding(rel, number, "R001-private-ipv4"))
            if _LOCAL_HOST.search(line):
                findings.append(Finding(rel, number, "R002-local-hostname"))
            if _MAC.search(line):
                findings.append(Finding(rel, number, "R003-mac-address"))
            findings.extend(
                Finding(rel, number, "R004-credential-assignment")
                for match in _CREDENTIAL.finditer(line)
                if not _is_placeholder(match.group(2))
            )
            lowered = line.lower()
            findings.extend(
                Finding(rel, number, f"D{index:03d}-denylist-entry")
                for index, entry in enumerate(deny, start=1)
                if entry in lowered
            )
    return findings


def scan_repository(root: Path, denylist_path: Path | None = None) -> list[Finding]:
    deny = load_denylist(denylist_path or root / "data" / "denylist.txt")
    return scan_gitignore(root) + scan_tree(root, deny)
