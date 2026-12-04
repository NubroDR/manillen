import os
import shutil
import subprocess
from pathlib import Path

import pytest


def _git_bash_roots():
    """Candidate Git for Windows installation folders, most specific first."""
    configured = os.environ.get("MANILLEN_GIT_BASH_ROOT")
    if configured:
        yield Path(configured)
    git = shutil.which("git")
    if git:
        yield Path(git).resolve().parents[1]
    for variable in ("ProgramW6432", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(variable)
        if base:
            yield Path(base) / "Git"
            yield Path(base) / "Programs" / "Git"


def _shell_paths():
    if os.name == "nt":
        for git_root in _git_bash_roots():
            bash = git_root / "bin" / "bash.exe"
            cygpath = git_root / "usr" / "bin" / "cygpath.exe"
            if bash.is_file() and cygpath.is_file():
                return [str(bash), "--noprofile", "--norc"], cygpath
        pytest.skip(
            "Git Bash and cygpath are required to exercise the entrypoint; "
            "set MANILLEN_GIT_BASH_ROOT to the Git for Windows folder."
        )
    shell = shutil.which("sh")
    if not shell:
        pytest.skip("A POSIX shell is required to exercise docker-entrypoint.sh.")
    return [shell], None


def _shell_path(path, converter):
    if converter is None:
        return str(path)
    return subprocess.run(
        [str(converter), "-u", str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _run_entrypoint(tmp_path, seed_dir, data_dir):
    shell, converter = _shell_paths()
    repository = Path(__file__).resolve().parents[1]
    script = (repository / "docker-entrypoint.sh").read_text(encoding="utf-8").replace(
        "/app/data-seed",
        _shell_path(seed_dir, converter),
    )
    test_entrypoint = tmp_path / "docker-entrypoint.sh"
    test_entrypoint.write_text(script, encoding="utf-8", newline="\n")
    environment = os.environ.copy()
    environment["MANILLEN_DATA_DIR"] = _shell_path(data_dir, converter)
    result = subprocess.run(
        shell + [
            _shell_path(test_entrypoint, converter),
            "sh",
            "-c",
            "printf entrypoint-started",
        ],
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout == "entrypoint-started"


SEED_PLAYERS = "Image seed"
SEED_PAIRINGS = "Player1,Player2,Count"
USER_PLAYERS = "User player"


def _make_seed(tmp_path):
    seed_dir = tmp_path / "image-seed"
    seed_dir.mkdir()
    (seed_dir / "AllPlayers.csv").write_text(SEED_PLAYERS, encoding="utf-8")
    (seed_dir / "pairings.csv").write_text(SEED_PAIRINGS, encoding="utf-8")
    (seed_dir / "Scorebladen.xlsx").write_bytes(b"template")
    return seed_dir


def test_docker_entrypoint_seeds_only_missing_files_in_legacy_datastore(tmp_path):
    seed_dir = _make_seed(tmp_path)
    data_dir = tmp_path / "mounted-data"
    data_dir.mkdir()
    existing_players = data_dir / "AllPlayers.csv"
    existing_players.write_text(USER_PLAYERS, encoding="utf-8")

    _run_entrypoint(tmp_path, seed_dir, data_dir)

    assert existing_players.read_text(encoding="utf-8") == USER_PLAYERS
    assert (data_dir / "pairings.csv").read_text(encoding="utf-8") == SEED_PAIRINGS
    assert (data_dir / "Scorebladen.xlsx").read_bytes() == b"template"
    assert (data_dir / "Scorebladen").is_dir()
    assert not (data_dir / "active-version.json").exists()
    assert not (data_dir / "versions").exists()


def test_docker_entrypoint_never_seeds_legacy_csvs_next_to_an_id_version(tmp_path):
    seed_dir = _make_seed(tmp_path)
    data_dir = tmp_path / "mounted-data"
    version_dir = data_dir / "versions" / "v_active"
    version_dir.mkdir(parents=True)
    (version_dir / "players.csv").write_text("PlayerID,Name,PoolMember,Active", encoding="utf-8")
    active_manifest = data_dir / "active-version.json"
    active_manifest.write_text('{"active_version":"v_active"}', encoding="utf-8")
    before = sorted(
        (path.relative_to(data_dir).as_posix(), path.read_bytes())
        for path in data_dir.rglob("*") if path.is_file()
    )

    _run_entrypoint(tmp_path, seed_dir, data_dir)

    assert not (data_dir / "AllPlayers.csv").exists()
    assert not (data_dir / "pairings.csv").exists()
    assert (data_dir / "Scorebladen.xlsx").read_bytes() == b"template"
    after = sorted(
        (path.relative_to(data_dir).as_posix(), path.read_bytes())
        for path in data_dir.rglob("*")
        if path.is_file() and path.name != "Scorebladen.xlsx"
    )
    assert after == before


def test_dockerfile_copies_every_local_module_the_app_imports():
    """The NAS image must contain each top-level module app.py pulls in.

    A missing COPY (e.g. ``versioned_data.py``) only shows up as a crash at
    container start, so follow the local imports and compare with the
    Dockerfile.
    """
    import ast
    import re

    root = Path(__file__).resolve().parents[1]
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    copied_files = set()
    for line in dockerfile.splitlines():
        if line.startswith("COPY "):
            copied_files.update(re.findall(r"([\w./-]+\.py)\b", line))
    copied_dirs = set(re.findall(r"^COPY (\w+)/ ", dockerfile, re.MULTILINE))

    local_modules = {path.stem for path in root.glob("*.py")}
    pending, seen, missing = ["app"], set(), set()
    while pending:
        module = pending.pop()
        if module in seen:
            continue
        seen.add(module)
        source = (root / f"{module}.py").read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module.split(".")[0]]
            else:
                continue
            for name in names:
                if name in local_modules:
                    if f"{name}.py" not in copied_files:
                        missing.add(name)
                    pending.append(name)
                elif (root / name).is_dir() and (root / name / "__init__.py").exists():
                    if name not in copied_dirs:
                        missing.add(name)
    assert not missing, f"Dockerfile does not copy: {sorted(missing)}"
