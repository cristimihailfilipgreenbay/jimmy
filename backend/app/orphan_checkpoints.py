"""Remove checkpoint rows whose conversation or Study Session no longer exists.

    docker compose exec backend python -m app.orphan_checkpoints           # count only
    docker compose exec backend python -m app.orphan_checkpoints --apply   # delete

Deleting a Study Space used to leave the LangGraph checkpoints of its chats, quizzes and
drafts behind; they hold run state, which includes message text (docs/security.md, R8).
Run it once on a database that has seen such deletions."""

import argparse

from app.checkpointer import close_checkpointer, delete_orphaned_checkpoints


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--apply", action="store_true", help="delete, do not only count"
    )
    args = parser.parse_args()
    try:
        counts = delete_orphaned_checkpoints(apply=args.apply)
    finally:
        close_checkpointer()
    verb = "Deleted" if args.apply else "Found (not deleted; use --apply)"
    total = sum(counts.values())
    detail = ", ".join(f"{table}: {n}" for table, n in counts.items())
    print(f"{verb} {total} orphaned checkpoint rows ({detail}).")


if __name__ == "__main__":
    main()
