from langgraph.types import Command
from src.agent.triage_graph import build_triage_graph, sqlite_checkpointer

CONFIG = {"configurable": {"thread_id": "t1"}}


def fake_triage(title, body):
    return {"duplicate_of": 5, "labels": ["Bug"], "related": [{"number": 5}]}


def start(tmp_path):
    log = tmp_path / "posted.jsonl"
    db = tmp_path / "c.db"
    graph = build_triage_graph(sqlite_checkpointer(db), fake_triage, log)
    graph.invoke({"title": "t", "body": "b"}, CONFIG)
    return graph, log, db


def test_run_pauses_before_posting(tmp_path):
    graph, log, _ = start(tmp_path)
    assert graph.get_state(CONFIG).next == ("approval",)
    assert not log.exists()


def test_resume_from_disk_and_approve(tmp_path):
    _, log, db = start(tmp_path)
    # A new graph and connection, like a new terminal
    graph = build_triage_graph(sqlite_checkpointer(db), fake_triage, log)
    final = graph.invoke(Command(resume="approve"), CONFIG)
    assert final["status"].startswith("posted")
    assert "duplicate of #5" in log.read_text(encoding="utf-8")


def test_reject_posts_nothing(tmp_path):
    graph, log, _ = start(tmp_path)
    final = graph.invoke(Command(resume="reject"), CONFIG)
    assert final["status"].startswith("rejected") and not log.exists()