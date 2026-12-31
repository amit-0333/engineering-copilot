"""Start a triage run, then approve or reject it later."""
import sys
import uuid
from langgraph.types import Command
from src.agent.triage_graph import build_triage_graph, sqlite_checkpointer

USAGE = """Usage:
  python -m src.agent.triage_cli start "title" "body"
  python -m src.agent.triage_cli approve RUN_ID
  python -m src.agent.triage_cli reject RUN_ID"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    graph = build_triage_graph(sqlite_checkpointer())

    if len(args) == 3 and args[0] == "start":
        run_id = uuid.uuid4().hex[:8]
        config = {"configurable": {"thread_id": run_id}}
        graph.invoke({"title": args[1], "body": args[2]}, config)
        print("\nProposed comment:\n" + graph.get_state(config).values["comment"])
        print(f"\nPaused. Run id: {run_id}")
    elif len(args) == 2 and args[0] in ("approve", "reject"):
        config = {"configurable": {"thread_id": args[1]}}
        # Only a paused run can be resumed, which also blocks posting twice
        if graph.get_state(config).next != ("approval",):
            raise SystemExit("No paused run with that id.")
        final = graph.invoke(Command(resume=args[0]), config)
        print(final["status"])
    else:
        print(USAGE)


if __name__ == "__main__":
    main()