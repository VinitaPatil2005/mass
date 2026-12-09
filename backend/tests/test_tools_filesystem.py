import pytest

from app.tools.filesystem import edit_file, grep_files, list_files, read_file, write_file


@pytest.fixture
def task_id(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    from app.core.config import get_settings
    get_settings.cache_clear()
    yield "t1"
    get_settings.cache_clear()


def test_write_read_roundtrip(task_id):
    r = write_file(task_id, "app/main.py", "print('hi')", overwrite=False)
    assert r.ok
    r2 = read_file(task_id, "app/main.py")
    assert r2.ok and r2.stdout == "print('hi')"


def test_write_requires_overwrite(task_id):
    assert write_file(task_id, "a.txt", "1").ok
    r = write_file(task_id, "a.txt", "2")
    assert not r.ok and "overwrite" in r.error
    assert read_file(task_id, "a.txt").stdout == "1"
    assert write_file(task_id, "a.txt", "2", overwrite=True).ok
    assert read_file(task_id, "a.txt").stdout == "2"


def test_write_creates_parents(task_id):
    assert write_file(task_id, "deep/nested/x.py", "code").ok
    assert read_file(task_id, "deep/nested/x.py").ok


def test_write_rejects_traversal(task_id):
    assert not write_file(task_id, "../evil.txt", "x").ok


def test_edit_file(task_id):
    write_file(task_id, "f.py", "a = 1\nb = 2\n")
    r = edit_file(task_id, "f.py", "b = 2", "b = 3")
    assert r.ok and r.diff and "b = 3" in r.diff
    assert read_file(task_id, "f.py").stdout == "a = 1\nb = 3\n"


def test_edit_exact_match_required(task_id):
    write_file(task_id, "f.py", "x = 1\n")
    r = edit_file(task_id, "f.py", "missing", "y")
    assert not r.ok


def test_edit_ambiguous_rejected(task_id):
    write_file(task_id, "f.py", "v = 1\nv = 2\n")
    r = edit_file(task_id, "f.py", "v =", "w =")
    assert not r.ok and "multiple" in r.error


def test_list_files(task_id):
    write_file(task_id, "a.py", "")
    write_file(task_id, "sub/b.py", "")
    r = list_files(task_id)
    assert r.ok and r.entries == ["a.py", "sub/b.py"]


def test_grep_files(task_id):
    write_file(task_id, "a.py", "def hello():\n    pass\n")
    write_file(task_id, "b.txt", "hello world\n")
    r = grep_files(task_id, "hello")
    assert r.ok and any("a.py:1" in e for e in r.entries)
    r2 = grep_files(task_id, "hello", include=r"\\.py$")
    assert all(e.startswith("a.py") for e in r2.entries)
