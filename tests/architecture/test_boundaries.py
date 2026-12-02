"""Module-boundary rules from design section 2.2, checked on the AST of every source file."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "backend" / "src" / "intuition_lab"
PKG = "intuition_lab"

# package -> intuition_lab subpackages it may import (besides itself)
ALLOWED: dict[str, set[str]] = {
    "core": set(),
    "rng": {"core"},
    "signal": {"core"},
    "engine": {"core"},
    "playback": {"core"},
    "storage": {"core"},
    "devices": {"core", "signal"},
    "research": {"core", "signal", "ai"},
    "bundle": {"core", "research", "storage", "playback", "ai", "signal"},
}
AI_PURE_MODULES = {"inference", "features", "explain", "baselines", "artifact"}
AI_PURE_ALLOWED = {"core", "signal", "ai"}
TIME_MODULES = {"time", "datetime"}
# modules that legitimately mention the reference directory (to exclude it)
REFERENCE_NAME_ALLOWED = {"scan.py"}


def module_name(path: Path, src: Path) -> str:
    parts = list(path.relative_to(src.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def resolve(module: str, node: ast.ImportFrom, src: Path) -> str:
    if node.level == 0:
        return node.module or ""
    base = module.split(".")
    is_package = (src.parent.joinpath(*base) / "__init__.py").exists()
    anchor = base if is_package else base[:-1]
    anchor = anchor[: len(anchor) - (node.level - 1)]
    return ".".join([*anchor, node.module] if node.module else anchor)


def imports_of(path: Path, src: Path = SRC) -> set[str]:
    module = module_name(path, src)
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            target = resolve(module, node, src)
            found.add(target)
            found.update(f"{target}.{alias.name}" for alias in node.names)
    return found


def internal_targets(path: Path, src: Path = SRC) -> set[str]:
    """Second-level intuition_lab packages imported by `path`."""
    result: set[str] = set()
    for name in imports_of(path, src):
        parts = name.split(".")
        if parts[0] == PKG and len(parts) > 1:
            result.add(parts[1])
    return result


def source_files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def test_source_tree_exists() -> None:
    assert (SRC / "core" / "ports.py").is_file()


@pytest.mark.parametrize("package", sorted(ALLOWED))
def test_package_dependencies(package: str) -> None:
    allowed = ALLOWED[package] | {package}
    for path in sorted((SRC / package).rglob("*.py")):
        bad = internal_targets(path) - allowed
        assert not bad, f"{path.relative_to(SRC)} imports forbidden packages {sorted(bad)}"


def test_ai_pure_modules_isolated() -> None:
    for path in sorted((SRC / "ai").rglob("*.py")):
        if path.stem in AI_PURE_MODULES:
            bad = internal_targets(path) - AI_PURE_ALLOWED
            assert not bad, f"{path.name} must not import {sorted(bad)}"
            assert not any(n.startswith(f"{PKG}.ai.training") for n in imports_of(path))


def test_rng_uses_secrets_not_random() -> None:
    for path in sorted((SRC / "rng").rglob("*.py")):
        assert "random" not in imports_of(path), f"{path.name} must use `secrets`"


def test_recovery_never_references_generator() -> None:
    for path in sorted((SRC / "engine").rglob("recovery*.py")):
        text = path.read_text(encoding="utf-8")
        assert not any(n.startswith(f"{PKG}.rng") for n in imports_of(path))
        assert "OutcomeGenerator" not in text and "draw(" not in text


def test_only_clock_reads_time() -> None:
    allowed = {SRC / "core" / "clock.py"}
    for path in source_files():
        if path in allowed:
            continue
        roots = {n.split(".")[0] for n in imports_of(path)}
        assert not roots & TIME_MODULES, f"{path.relative_to(SRC)} must use the injected Clock"


def test_vault_token_only_in_storage_vault() -> None:
    for path in source_files():
        if path.relative_to(SRC).as_posix() in {"core/sealed.py", "storage/vault.py"}:
            continue
        assert "VAULT_TOKEN" not in path.read_text(encoding="utf-8"), path.name


def test_no_reference_material_used() -> None:
    for path in source_files():
        if path.name in REFERENCE_NAME_ALLOWED:
            continue
        assert "_reference" not in path.read_text(encoding="utf-8"), path.name


# --- the checker itself must catch violations ------------------------------------------------


def test_checker_detects_violations(tmp_path: Path) -> None:
    src = tmp_path / "intuition_lab"
    (src / "engine").mkdir(parents=True)
    (src / "__init__.py").write_text("", encoding="utf-8")
    (src / "engine" / "__init__.py").write_text("", encoding="utf-8")
    bad = src / "engine" / "bad.py"
    bad.write_text(
        "import time\nfrom ..rng.generator import CsprngGenerator\n"
        "from intuition_lab.storage import vault\n",
        encoding="utf-8",
    )
    assert {"rng", "storage"} <= internal_targets(bad, src)
    assert "time" in imports_of(bad, src)
    pkg_init = src / "engine" / "__init__.py"
    pkg_init.write_text("from ..devices import x\n", encoding="utf-8")
    assert "devices" in internal_targets(pkg_init, src)
