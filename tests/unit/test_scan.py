# il-scan: ignore-file
"""Scanner tests. Every 'secret' below is fake test data built at runtime."""

from __future__ import annotations

from pathlib import Path

from intuition_lab.scan import GitIgnore, scan_gitignore, scan_repository

GOOD_GITIGNORE = "_reference/\ndata/\n.env\n.env.*\n!.env.example\n*.db\n"


def _tree(tmp_path: Path, files: dict[str, str], gitignore: str = GOOD_GITIGNORE) -> Path:
    (tmp_path / ".gitignore").write_text(gitignore, encoding="utf-8")
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def _rules(findings: list) -> set[str]:  # type: ignore[type-arg]
    return {f.rule.split("-")[0] for f in findings}


def test_clean_tree(tmp_path: Path) -> None:
    root = _tree(tmp_path, {"src/a.py": "x = 1\n", ".env.example": "IL_ESP32_HOST=\n"})
    assert scan_repository(root) == []


def test_detects_planted_secrets(tmp_path: Path) -> None:
    private_ip = ".".join(["192", "168", "1", "77"])
    mac = ":".join(["aa", "bb", "cc", "dd", "ee", "ff"])
    files = {
        "a.md": f"device at {private_ip}\n",
        "b.py": "password = 'Zq81kd'\n",
        "c.txt": "printer" + ".local\n",
        "d.txt": f"mac {mac}\n",
        "notes/firmware_copy.ino": "void setup() {}\n",
    }
    findings = scan_repository(_tree(tmp_path, files))
    assert {"R001", "R002", "R003", "R004", "F003"} <= _rules(findings)


def test_findings_never_contain_secret_text(tmp_path: Path) -> None:
    secret = "Hx" + "93kQpz"
    root = _tree(tmp_path, {"a.py": f"password = '{secret}'\n"})
    for finding in scan_repository(root):
        assert secret not in str(finding)


def test_placeholders_are_not_findings(tmp_path: Path) -> None:
    root = _tree(tmp_path, {"a.md": "password = <your_password>\nssid=changeme\n"})
    assert scan_repository(root) == []


def test_ignored_paths_are_not_scanned(tmp_path: Path) -> None:
    private_ip = ".".join(["10", "0", "0", "5"])
    files = {
        "_reference/x.ino": f"ip {private_ip}\n",
        "data/notes.txt": f"{private_ip}\n",
        ".env.local": f"IL_ESP32_HOST={private_ip}\n",
    }
    assert scan_repository(_tree(tmp_path, files)) == []


def test_unignored_env_and_db_files_flagged(tmp_path: Path) -> None:
    root = _tree(tmp_path, {".env.local": "A=1\n", "x.db": ""}, gitignore="_reference/\ndata/\n")
    rules = _rules(scan_repository(root))
    assert {"F001", "F002", "GI002"} <= rules


def test_denylist(tmp_path: Path) -> None:
    root = _tree(tmp_path, {"a.md": "Network: MyHomeNet-5G\n"})
    deny = tmp_path / "deny.txt"
    deny.write_text("myhomenet\n", encoding="utf-8")
    assert _rules(scan_repository(root, deny)) == {"D001"}


def test_kiro_directory_must_not_be_ignored(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text(GOOD_GITIGNORE + ".kiro/\n", encoding="utf-8")
    assert "GI003" in _rules(scan_gitignore(tmp_path))


def test_gitignore_matcher() -> None:
    gi = GitIgnore(GOOD_GITIGNORE.splitlines())
    assert gi.is_ignored("_reference/a.ino")
    assert gi.is_ignored("data/research.db")
    assert gi.is_ignored(".env.local")
    assert not gi.is_ignored(".env.example")
    assert gi.is_ignored("backend/x.db")
    assert not gi.is_ignored("backend/src/a.py")
