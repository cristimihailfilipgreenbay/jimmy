"""Long-conversation recall: does the Tutor still know what was said before a summary?

Each scenario is a conversation with one early fact (something the Student said, or the
Tutor gave) followed by unrelated chat. The older messages are replaced by a Conversation
summary exactly as the app does it (`summarise`, `model_history`), then the Tutor is asked
about the early fact. Scored by looking for the fact in the answer, so no judge is needed."""

import json
import logging
import uuid
from pathlib import Path

from app.chat.compaction import model_history, summarise
from app.chat.models import Message, Thread
from app.config import get_settings
from eval import tutor
from eval.checks import Score, share

log = logging.getLogger(__name__)

SCENARIOS = Path(__file__).parent / "long_conversation.json"


def remembered(text: str, any_of: list[str], all_of: list[str]) -> bool:
    lowered = text.lower()
    return (not any_of or any(p in lowered for p in any_of)) and all(
        p in lowered for p in all_of
    )


def _rows(pairs: list[list[str]]) -> list[Message]:
    rows = []
    for user, assistant in pairs:
        rows.append(Message(id=uuid.uuid4(), role="user", content=user))
        rows.append(Message(id=uuid.uuid4(), role="assistant", content=assistant))
    return rows


def run(spaces: dict, writer) -> tuple[Score, list[dict]]:
    data = json.loads(SCENARIOS.read_text())
    keep = get_settings().compaction_keep_messages
    results = []
    for scenario in data["scenarios"]:
        rows = _rows(scenario["early"] + data["filler"])
        older = rows[:-keep]
        row = {"id": scenario["id"], "question": scenario["question"], "ok": None}
        try:
            summary = summarise(writer, None, older)
            thread = Thread(summary=summary, summary_through=older[-1].id)
            answer = tutor.ask(
                {
                    "id": scenario["id"],
                    "space": "biology",
                    "category": "conversation",
                    "question": scenario["question"],
                    "reference": "",
                },
                spaces["biology"],
                history=model_history(thread, rows),
            )
        except Exception:
            log.warning("%s failed", scenario["id"], exc_info=True)
            results.append(row)
            continue
        if answer.error:
            results.append(row)
            continue
        row["answer"] = answer.text
        row["summary_kept_it"] = remembered(
            summary, scenario.get("expect_any", []), scenario.get("expect_all", [])
        )
        row["ok"] = remembered(
            answer.text, scenario.get("expect_any", []), scenario.get("expect_all", [])
        )
        results.append(row)
    scored = [r for r in results if r["ok"] is not None]
    score = Score(
        "Recall after a Conversation summary",
        share(sum(r["ok"] for r in scored), len(scored)),
        len(scored),
        len(results),
        "early facts the Tutor still gives once the older messages are only a summary",
    )
    return score, results
