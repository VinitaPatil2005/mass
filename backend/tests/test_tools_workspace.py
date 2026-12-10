import pytest

from app.core.config import get_settings
from app.services.workspace import (
    WorkspaceError,
    get_workspace,
    resolve_path,
    workspace_root,
)


@pytest.fixture
def ws_root(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_get_workspace_creates(ws_root):
    ws = get_workspace("task-1")
    assert ws == ws_root / "task-1"
    assert ws.exists()


def test_get_workspace_rejects_evil_ids(ws_root):
    for bad in ["../evil", "a/b", "a\\b", "", " "]:
        with pytest.raises(WorkspaceError):
            get_workspace(bad)


def test_resolve_path_rejects_absolute(ws_root):
    with pytest.raises(WorkspaceError):
        resolve_path("t1", "/etc/passwd")


def test_resolve_path_rejects_traversal(ws_root):
    for bad in ["../out", "sub/../../out", "a/../.."]:
        with pytest.raises(WorkspaceError):
            resolve_path("t1", bad)


def test_resolve_path_rejects_symlink_escape(ws_root):
    outside = ws_root / "outside.txt"
    outside.write_text("secret")
    ws = get_workspace("t1")
    (ws / "link.txt").symlink_to(outside)
    with pytest.raises(WorkspaceError):
        resolve_path("t1", "link.txt", must_exist=True)


def test_resolve_path_normal(ws_root):
    ws = get_workspace("t1")
    (ws / "app").mkdir()
    (ws / "app" / "main.py").write_text("import os\n")
    p = resolve_path("t1", "app/main.py", must_exist=True)
    assert p == ws / "app" / "main.py"


def test_workspace_root_from_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    get_settings.cache_clear()
    assert workspace_root() == tmp_path.resolve()
    get_settings.cache_clear()
