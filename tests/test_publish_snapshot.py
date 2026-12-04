import ast
from pathlib import Path

import pytest

from github_publish import SNAPSHOT_ARCHIVE


def test_publisher_transfers_one_derived_snapshot_archive():
    assert SNAPSHOT_ARCHIVE == "static_snapshot.zip"


def test_docker_image_includes_the_generator_imports_used_by_publisher():
    dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
    contents = dockerfile.read_text(encoding="utf-8")

    assert "github_publish.py generate_static_snapshot.py ./" in contents
    assert "COPY manillen_core/ ./manillen_core/" in contents


def _copied_python_files(repository):
    copied = set()
    for line in (repository / "Dockerfile").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if parts[:1] == ["COPY"]:
            for source in parts[1:-1]:
                path = repository / source.rstrip("/")
                if path.is_dir():
                    copied.update(p.relative_to(repository).as_posix() for p in path.rglob("*.py"))
                elif source.endswith(".py"):
                    copied.add(source)
    return copied


def _local_imports(repository, relative):
    tree = ast.parse((repository / relative).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module)
    found = set()
    for name in names:
        for candidate in (name.replace(".", "/") + ".py", name.replace(".", "/") + "/__init__.py"):
            if (repository / candidate).is_file():
                found.add(candidate)
    return found


@pytest.mark.parametrize("entry", ["app.py", "diagnose_data.py", "repair_data.py"])
def test_docker_image_contains_every_local_module_its_tools_import(entry):
    """The diagnosis and repair tools run inside the NAS container."""
    repository = Path(__file__).resolve().parents[1]
    copied = _copied_python_files(repository)
    missing, todo, seen = set(), [entry], set()
    while todo:
        relative = todo.pop()
        if relative in seen:
            continue
        seen.add(relative)
        if relative not in copied:
            missing.add(relative)
        todo.extend(_local_imports(repository, relative))
    assert missing == set()
