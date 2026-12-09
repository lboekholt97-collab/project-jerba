"""Layer rules from AGENTS.md: world rules must not depend on terminal, HTTP, database or SDKs.

Dependencies point inward only: cli -> adapters -> engine -> domain. `tools` (the disposable
Phase 0 benchmark) stays self-contained. A new package or module must be classified here.
"""

import ast
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "jerba"
STDLIB = set(sys.stdlib_module_names)
# Standard-library modules that mean I/O, hardware or a process boundary: never in the core.
IMPURE = {"sqlite3", "subprocess", "socket", "ctypes", "http", "urllib", "asyncio", "threading"}
THIRD_PARTY = {"pydantic", "httpx", "PIL"}  # PIL only in the asset tool (ADR 0013)

# layer -> jerba layers it may import, and third-party packages it may use
RULES = {
    "domain": ({"domain"}, set()),
    "engine": ({"domain", "engine"}, {"pydantic"}),
    "adapters": ({"domain", "engine", "adapters"}, {"pydantic", "httpx"}),
    "cli": ({"domain", "engine", "adapters", "cli"}, {"pydantic", "httpx"}),
    "tools": ({"tools"}, {"pydantic", "httpx", "PIL"}),
}
CORE = {"domain", "engine"}


def modules():
    return sorted(p for p in SRC.rglob("*.py") if "__pycache__" not in p.parts)


def layer_of(path: Path) -> str | None:
    parts = path.relative_to(SRC).parts
    return parts[0] if len(parts) > 1 else None


def imported(path: Path, layer: str | None = None):
    """Yield (top-level module, next name) for every import, even inside functions."""
    layer = layer or layer_of(path)
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0], alias.name.split(".")[1:2]
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative import: stays within the importing package
                yield "jerba", [layer]
            elif node.module == "jerba":
                yield "jerba", [alias.name for alias in node.names][:1]
            else:
                name = node.module or ""
                yield name.split(".")[0], name.split(".")[1:2]


def test_every_module_belongs_to_a_known_layer():
    stray = [str(p.relative_to(SRC)) for p in modules() if layer_of(p) not in RULES | {None: 0}]
    assert not stray, f"Classify new packages in tests/test_architecture.py: {stray}"
    top_level = [p.name for p in modules() if layer_of(p) is None]
    assert top_level == ["__init__.py"]  # no loose modules beside the layers


@pytest.mark.parametrize("path", modules(), ids=lambda p: str(p.relative_to(SRC)))
def test_imports_point_inward_only(path):
    layer = layer_of(path)
    if layer is None:
        return
    allowed_layers, allowed_third_party = RULES[layer]
    for top, rest in imported(path):
        if top == "jerba":
            target = rest[0] if rest else None
            assert target in allowed_layers, f"{layer} must not import jerba.{target}"
        elif top in STDLIB:
            assert not (layer in CORE and top in IMPURE), f"{layer} must stay free of {top}"
        elif top in THIRD_PARTY:
            assert top in allowed_third_party, f"{layer} must not import {top}"
        elif layer == "tools" and (SRC / "tools" / f"{top}.py").exists():
            continue  # script mode: `python src/jerba/tools/benchmark.py` imports its siblings
        else:
            pytest.fail(f"{layer} imports unreviewed dependency {top}")


def test_the_rule_actually_detects_a_violation(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text(
        "import sqlite3" + chr(10) + "from jerba.adapters import sampling" + chr(10),
        encoding="utf-8",
    )
    found = {(top, tuple(rest)) for top, rest in imported(bad, "domain")}
    assert ("sqlite3", ()) in found and ("jerba", ("adapters",)) in found
    assert "sqlite3" in IMPURE and "adapters" not in RULES["domain"][0]
