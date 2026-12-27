"""Which folder py2store reads its configs from. Each case imports it in a new process
whose home folder is a scratch one."""

import json
import os
import subprocess
import sys

import pytest

SCRIPT = """
import json, warnings
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    import py2store
    from py2store import access
print("RESULT" + json.dumps({
    "folder": access.user_configs_dirpath,
    "configs": dict(access.user_configs),
    "my": sorted(access.myconfigs),
    "warnings": [str(w.message) for w in caught if w.category is FutureWarning],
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


def _import_py2store(home, **env):
    data = str(home / "data")
    env = {
        **{k: v for k, v in os.environ.items() if "PY2STORE" not in k},
        "HOME": str(home),
        "USERPROFILE": str(home),
        "CONFIG2PY_DATA_DIR": data,
        **env,
    }
    out = subprocess.run(
        [sys.executable, "-c", SCRIPT], env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    [line] = [x for x in out.stdout.splitlines() if x.startswith("RESULT")]
    result = json.loads(line[len("RESULT") :])
    assert result.pop("trouble") == []
    return result


def test_without_an_old_folder_the_app_data_folder_is_used(home):
    got = _import_py2store(home)
    assert got == {"folder": str(_new(home)), "configs": {}, "my": [], "warnings": []}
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


def test_an_old_folder_with_nothing_in_it_is_left_aside(home):
    (_old(home) / "my").mkdir(parents=True)
    got = _import_py2store(home)
    assert got["folder"] == str(_new(home)) and got["warnings"] == []


@pytest.mark.skipif(sys.platform == "win32", reason="links need a privilege there")
def test_an_old_folder_that_holds_a_link_is_read(home):
    elsewhere = home / "elsewhere"
    _put(elsewhere, "mine.json", 1)
    _old(home).mkdir()
    (_old(home) / "my").symlink_to(elsewhere)
    got = _import_py2store(home)
    assert got["folder"] == str(_old(home)) and got["my"] == ["mine.json"]


@pytest.mark.parametrize("which", [_old, lambda home: home / "chosen"])
def test_the_environment_variable_wins_without_a_warning(home, which):
    _put(_old(home), "conf.json", "old")
    _put(home / "chosen", "conf.json", "chosen")
    got = _import_py2store(home, PY2STORE_CONFIGS_DIR=str(which(home)))
    assert got["folder"] == str(which(home)) and got["warnings"] == []
