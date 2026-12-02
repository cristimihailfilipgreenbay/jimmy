"""Compacting a long chat: the older messages become a Conversation summary.

Once the history passes a share of the Tutor model's context window (`COMPACTION_THRESHOLD`),
every message but the last few (`COMPACTION_KEEP_MESSAGES`) is replaced, for the model, by a
summary written by the background model. The messages stay in the chat; the summary and the
last message it covers are kept with the thread. A summary is never a Source."""

import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.chat.models import Message, Thread
from app.chat.runner import history_messages
from app.chat.schemas import ContextOut
from app.config import get_settings
from app.ledger.clients import chat_model
from app.ledger.service import DailyLimitReached
from app.settings.openrouter import context_window

log = logging.getLogger(__name__)

CHARS_PER_TOKEN = 4
MAX_SUMMARY_CHARS = 4000

SUMMARY_POLICY = """You write the memory of a study chat between a Student and a tutor. \
Summarise the conversation so far so the tutor can carry on without the older messages: \
what the Student is studying and wants, what has been explained and what the Student \
understood or got wrong, decisions made, and questions still open. Keep names, numbers, \
definitions and any facts the Student gave about themself. Write plain prose in the \
Student's language, in at most 300 words. Do not add facts, do not use [n] citation \
markers, and do not address the Student."""


def estimate_tokens(texts: list[str]) -> int:
    """A rough token count: four characters to a token."""
    return sum(len(t) for t in texts) // CHARS_PER_TOKEN + len(texts)


def needs_compaction(tokens: int, window: int, threshold: float) -> bool:
    return tokens > window * threshold


def live_messages(rows: list[Message], summary_through) -> list[Message]:
    """The messages the summary does not cover. All of them when there is no summary, or
    when the message it ends on is gone."""
    if summary_through is None:
        return rows
    for index, row in enumerate(rows):
        if row.id == summary_through:
            return rows[index + 1 :]
    return rows


def history_tokens(thread: Thread, rows: list[Message]) -> int:
    texts = [m.content for m in live_messages(rows, thread.summary_through)]
    if thread.summary:
        texts.append(thread.summary)
    return estimate_tokens(texts)


def summarise(model, previous: str | None, messages: list[Message]) -> str:
    lines = [
        f"{'Student' if m.role == 'user' else 'Tutor'}: {m.content}" for m in messages
    ]
    text = "\n\n".join(lines)
    if previous:
        text = f"Summary so far:\n{previous}\n\nNew messages:\n{text}"
    reply = model.invoke(
        [SystemMessage(SUMMARY_POLICY), HumanMessage(text)],
        config={"metadata": {"purpose": "summary"}},
    )
    return (reply.text if hasattr(reply, "text") else str(reply.content)).strip()[
        :MAX_SUMMARY_CHARS
    ]


class CompactionFailed(Exception):
    """The summary could not be written: the chat is left as it was."""


def messages_to_summarise(thread: Thread, rows: list[Message]) -> list[Message]:
    """Every message the summary does not cover yet, except the last few."""
    live = live_messages(rows, thread.summary_through)
    keep = get_settings().compaction_keep_messages
    return live[:-keep] if keep else live


def context_for(thread: Thread, rows: list[Message], tutor_model: str) -> ContextOut:
    """How full the model's window is for this chat, and whether summarising would help."""
    settings = get_settings()
    window = context_window(tutor_model)
    return ContextOut(
        model=tutor_model,
        window_tokens=window,
        used_tokens=history_tokens(thread, rows),
        threshold_tokens=int(window * settings.compaction_threshold),
        summarised=thread.summary is not None,
        compactable=bool(messages_to_summarise(thread, rows)),
    )


def should_offer(context: ContextOut) -> bool:
    """Past the threshold with something to summarise: the Student is asked, never made."""
    return context.compactable and needs_compaction(
        context.used_tokens, context.window_tokens, get_settings().compaction_threshold
    )


def compact(session, thread: Thread, rows: list[Message], model=None) -> None:
    """Replace the older messages by a summary, when the Student asked for it. Raises
    `CompactionFailed` (the chat is unchanged) or `DailyLimitReached`."""
    settings = get_settings()
    old = messages_to_summarise(thread, rows)
    if not old:
        raise CompactionFailed("There is nothing to summarise yet.")
    if model is None:
        if not settings.background_model or not settings.openrouter_api_key:
            raise CompactionFailed("No model is set up to write the summary.")
        model = chat_model("summary", settings.background_model, temperature=0.2)
    try:
        summary = summarise(model, thread.summary, old)
    except DailyLimitReached:
        raise
    except Exception as exc:
        log.warning("Could not summarise chat %s", thread.id, exc_info=True)
        raise CompactionFailed(str(exc)) from exc
    if not summary:
        raise CompactionFailed("The summary came back empty.")
    thread.summary = summary
    thread.summary_through = old[-1].id
    session.commit()


def model_history(thread: Thread, rows: list[Message]) -> list:
    """What the Tutor is sent as the earlier conversation: the summary, then the messages
    it does not cover."""
    history = history_messages(live_messages(rows, thread.summary_through))
    if not thread.summary:
        return history
    note = (
        "Summary of the earlier part of this conversation (memory only, never a "
        f"source, do not cite it):\n{thread.summary}"
    )
    return [SystemMessage(note), *history]
