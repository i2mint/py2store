"""Which folder py2store reads its configs from. Where it matters, a case imports it
in a new process whose home folder is a scratch one."""

import json
import os
import subprocess
import sys

import pytest

SCRIPT = """
import json, os, warnings
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    import py2store
    from py2store import access
print("RESULT" + json.dumps({
    "folder": access.user_configs_dirpath,
    "configs": dict(access.user_configs),
    "my": sorted(access.myconfigs),
    "warnings": [str(w.message) for w in caught if w.category is FutureWarning],
    "warned_at": [os.path.basename(w.filename) for w in caught if w.category is FutureWarning],
    "trouble": [str(w.message) for w in caught if "exception" in str(w.message)],
}))
"""


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


def _old(home):
    return home / ".py2store_configs"


def _new(home):
    return home / "data" / "py2store"


def _put(folder, name, content):
    file = folder / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(content))


def _files(home):
    return {
        str(p.relative_to(home)): p.read_text() for p in home.rglob("*") if p.is_file()
    }


def _run(home, *args, **env):
    env = {
        **{k: v for k, v in os.environ.items() if "PY2STORE" not in k},
        "HOME": str(home),
        "USERPROFILE": str(home),
        "CONFIG2PY_DATA_DIR": str(home / "data"),
        **env,
    }
    out = subprocess.run(
        [sys.executable, *args], env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    return out


def _import_py2store(home, **env):
    out = _run(home, "-c", SCRIPT, **env)
    [line] = [x for x in out.stdout.splitlines() if x.startswith("RESULT")]
    result = json.loads(line[len("RESULT") :])
    assert result.pop("trouble") == []
    return result


def test_without_an_old_folder_the_app_data_folder_is_used(home):
    got = _import_py2store(home)
    assert (got["configs"], got["my"], got["warnings"]) == ({}, [], [])
    assert got["folder"] == str(_new(home))
    assert not _old(home).exists()
    _put(_new(home), "conf.json", 1)
    _put(_new(home), "my/mine.json", 2)
    got = _import_py2store(home)
    assert (got["configs"], got["my"]) == ({"conf": 1}, ["mine.json"])


@pytest.mark.parametrize("name", ["conf.json", "my/mine.json", "stores/json/s.json"])
def test_an_old_folder_with_files_is_read_with_one_warning(home, name):
    _put(_old(home), name, 1)
    before = _files(home)
    got = _import_py2store(home)
    assert got["folder"] == str(_old(home))
    [warning] = got["warnings"]
    assert got["warned_at"] == ["__init__.py"], "where access is imported"
    assert str(_new(home)) in warning and "PY2STORE_CONFIGS_DIR" in warning
    assert _files(home) == before, "nothing copied or moved"
    assert not _new(home).exists()


def test_the_old_folder_wins_when_both_hold_files(home):
    _put(_old(home), "conf.json", "old")
    _put(_new(home), "conf.json", "new")
    before = _files(home)
    got = _import_py2store(home)
    assert got["configs"] == {"conf": "old"} and len(got["warnings"]) == 1
    assert _files(home) == before


@pytest.mark.parametrize("litter", [None, ".DS_Store", "my/Thumbs.db"])
def test_an_old_folder_with_nothing_in_it_is_left_aside(home, litter):
    (_old(home) / "my").mkdir(parents=True)
    if litter:
        _put(_old(home), litter, "")
    got = _import_py2store(home)
    assert got["folder"] == str(_new(home)) and got["warnings"] == []


needs_links = pytest.mark.skipif(
    sys.platform == "win32", reason="making a link needs a privilege there"
)


@needs_links
def test_an_old_folder_that_holds_a_link_is_read(home):
    elsewhere = home / "elsewhere"
    elsewhere.mkdir()  # empty for now: that it is linked to is enough
    _old(home).mkdir()
    (_old(home) / "my").symlink_to(elsewhere)
    got = _import_py2store(home)
    assert got["folder"] == str(_old(home)) and len(got["warnings"]) == 1


@needs_links
def test_an_old_folder_that_is_not_there_right_now_is_not_replaced(home):
    """A link to a drive that is not mounted, say."""
    _old(home).symlink_to(home / "unmounted")
    script = "from py2store import access; print(access.DFLT_PY2STORE_CONFIG_DIR)"
    out = _run(home, "-c", script)
    assert out.stdout.splitlines()[-1] == str(_old(home))
    assert not _new(home).exists()


@needs_links
def test_an_old_folder_that_is_a_link_to_the_new_one_has_nothing_to_move(home):
    _put(_new(home), "conf.json", 1)
    _old(home).symlink_to(_new(home))
    got = _import_py2store(home)
    assert got["configs"] == {"conf": 1} and got["warnings"] == []


@pytest.mark.skipif(sys.platform == "win32", reason="the home is found otherwise there")
def test_without_a_known_home_no_folder_is_made(home):
    """No HOME, and a user the system does not know, as in some containers."""
    script = """
import os, pwd
os.environ.pop("HOME", None)
for name in ("CONFIG2PY_DATA_DIR", "XDG_DATA_HOME"):
    os.environ.pop(name, None)
def unknown(uid):
    raise KeyError(uid)
pwd.getpwuid = unknown
os.chdir(%r)
import py2store
"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _run(home, "-c", script % str(home), PYTHONPATH=root)
    assert list(home.iterdir()) == []


def test_a_folder_that_cannot_be_listed_counts_as_holding_something(monkeypatch, tmp_path):
    from py2store import access

    def refuse(path):
        raise PermissionError(path)

    monkeypatch.setattr(access.os, "scandir", refuse)
    assert access._holds_something(str(tmp_path))


def test_a_warning_turned_into_an_error_is_that_warning(home):
    _put(_old(home), "conf.json", 1)
    script = """
try:
    import py2store
except FutureWarning as warning:
    import sys
    print("stopped by", warning)
"""
    out = _run(home, "-W", "error::FutureWarning", "-c", script)
    assert "stopped by py2store reads its configs from" in out.stdout
    assert "exception when trying to get configs" not in out.stderr


@pytest.mark.parametrize("which", [_old, lambda home: home / "chosen"])
def test_the_environment_variable_wins_without_a_warning(home, which):
    _put(_old(home), "conf.json", "old")
    _put(home / "chosen", "conf.json", "chosen")
    got = _import_py2store(home, PY2STORE_CONFIGS_DIR=str(which(home)))
    assert got["folder"] == str(which(home)) and got["warnings"] == []
