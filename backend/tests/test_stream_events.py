import json

import pytest

from app.api import routes


class FakeGraph:
    def __init__(self, updates, next_nodes=("tester",)):
        self._updates = updates
        self._next = next_nodes

    async def astream(self, input_state, config, stream_mode=None):
        yield (
            "custom",
            {"agent": "backend_developer", "step": "Writing files", "detail": "app/main.py"},
        )
        for update in self._updates:
            yield ("updates", update)

    def get_state(self, config):
        return type("Snapshot", (), {"next": self._next})()


async def _collect(graph):
    events = []
    async for frame in routes._stream_graph({}, "thread-1"):
        assert frame.startswith("data: ")
        events.append(json.loads(frame[len("data: "):]))
    return events


@pytest.mark.asyncio
async def test_stream_emits_tool_events_and_payload(monkeypatch):
    update = {
        "backend_developer": {
            "backend_code": {"framework": "FastAPI"},
            "generated_files": [{"path": "app/main.py", "chars": 10}],
            "tool_results": [
                {"tool": "write_file", "ok": True, "exit_code": None, "entries": [], "error": None},
                {"tool": "run_command", "ok": False, "exit_code": 1, "entries": [], "error": "syntax error"},
            ],
        }
    }
    monkeypatch.setattr(routes, "mass_orchestrator", FakeGraph([update]))
    events = await _collect(routes.mass_orchestrator)

    tool_events = [e for e in events if e.get("status") == "tool"]
    assert len(tool_events) == 2
    assert tool_events[0]["tool"] == "write_file" and tool_events[0]["ok"] is True
    assert tool_events[1]["exit_code"] == 1 and "syntax error" in tool_events[1]["detail"]

    completed = next(e for e in events if e.get("status") == "completed")
    assert completed["agent"] == "backend_developer"
    assert completed["data"]["generated_files"][0]["path"] == "app/main.py"
    assert len(completed["data"]["tool_results"]) == 2

    progress = next(e for e in events if e.get("status") == "progress")
    assert progress["step"] == "Writing files"

    waiting = events[-1]
    assert waiting["status"] == "waiting_for_review"
    assert waiting["next"] == ["tester"]


@pytest.mark.asyncio
async def test_stream_includes_bug_report_for_tester(monkeypatch):
    update = {
        "tester": {
            "execution_result": {"exit_code": 1},
            "bug_report": {"failing_tests": ["test_api.py::test_health"]},
            "tool_results": [],
        }
    }
    monkeypatch.setattr(routes, "mass_orchestrator", FakeGraph([update]))
    events = await _collect(routes.mass_orchestrator)

    completed = next(e for e in events if e.get("status") == "completed")
    assert completed["data"]["bug_report"]["failing_tests"] == ["test_api.py::test_health"]
    assert not [e for e in events if e.get("status") == "tool"]
