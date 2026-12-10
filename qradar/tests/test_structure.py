"""
The two layout invariants this scenario is organised around, as tests rather than conventions:

  1. Nothing under qradar/ manipulates sys.path. The shared package is installed (`pip install -e qradar`), so an
     import resolves by name wherever the importing file sits.
  2. Dependencies point one way. A file in a challenge folder may import the shared package; nothing outside a
     challenge folder may import from one, and no challenge may import from another.

Breaking either is how the layout eroded last time: a shared package inside a chronology folder, reached sideways.
"""

import ast
from pathlib import Path

import pytest

QRADAR_DIR = Path(__file__).resolve().parents[1]
CHALLENGE_DIRS = sorted(p for p in QRADAR_DIR.glob("challenge-*") if p.is_dir())
SKIPPED_DIRS = {".venv", "node_modules", "dist", "__pycache__", ".pytest_cache", ".ruff_cache", "build"}
PATH_CALLS = ("insert", "append", "extend")


def python_files() -> list[Path]:
    """Every Python file of this scenario; third-party and build output are not ours to police."""
    return [p for p in QRADAR_DIR.rglob("*.py") if not SKIPPED_DIRS & set(p.relative_to(QRADAR_DIR).parts)]


def challenge_of(path: Path) -> str | None:
    """The name of the challenge folder `path` lives in, or None when it sits outside all of them."""
    first = path.relative_to(QRADAR_DIR).parts[0]
    return first if first.startswith("challenge-") else None


def test_the_scenario_has_one_folder_per_challenge():
    assert [p.name for p in CHALLENGE_DIRS] == [
        "challenge-0-setup", "challenge-1-build", "challenge-2-monitor", "challenge-3-evaluate", "challenge-4-deploy"]
    for folder in CHALLENGE_DIRS:
        assert (folder / "README.md").exists(), f"{folder.name} has no README.md"


@pytest.mark.parametrize("path", python_files(), ids=lambda p: str(p.relative_to(QRADAR_DIR)).replace("\\", "/"))
def test_no_file_modifies_sys_path(path):
    """`sys.path.insert(...)`, `sys.path.append(...)` and `sys.path = ...` are all out."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    offenders = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if (isinstance(func, ast.Attribute) and func.attr in PATH_CALLS
                    and isinstance(func.value, ast.Attribute) and func.value.attr == "path"
                    and isinstance(func.value.value, ast.Name) and func.value.value.id == "sys"):
                offenders.append(f"line {node.lineno}: sys.path.{func.attr}(...)")
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (isinstance(target, ast.Attribute) and target.attr == "path"
                        and isinstance(target.value, ast.Name) and target.value.id == "sys"):
                    offenders.append(f"line {node.lineno}: sys.path = ...")
    assert not offenders, f"{path.relative_to(QRADAR_DIR)} modifies sys.path: {'; '.join(offenders)}"


def imported_module_roots(path: Path) -> set[str]:
    """The top-level name of every module this file imports, relative imports left out."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def modules_of(folder: Path) -> dict[str, Path]:
    """The importable module names a challenge folder offers: its own programs and their tests."""
    return {p.stem: p for p in folder.rglob("*.py")
            if not SKIPPED_DIRS & set(p.relative_to(QRADAR_DIR).parts) and p.stem != "__init__"}


@pytest.mark.parametrize("path", python_files(), ids=lambda p: str(p.relative_to(QRADAR_DIR)).replace("\\", "/"))
def test_nothing_imports_sideways_into_a_challenge_folder(path):
    """A challenge's modules are private to it: only files inside the same folder may import them."""
    home, imported = challenge_of(path), imported_module_roots(path)
    for folder in CHALLENGE_DIRS:
        if folder.name == home:
            continue   # a file may import its own challenge's modules
        for name, module in modules_of(folder).items():
            assert name not in imported, (
                f"{path.relative_to(QRADAR_DIR)} imports `{name}`, which lives in another challenge folder: "
                f"{module.relative_to(QRADAR_DIR)}. Move what they share into qradar_core instead.")
