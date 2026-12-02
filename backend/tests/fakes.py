"""Fake models for the tests."""

from pydantic import BaseModel


class _Structured:
    def __init__(self, model, schema: type[BaseModel]):
        self.model, self.schema = model, schema

    def invoke(self, messages, config=None):
        reply = self.model.invoke(messages)
        text = reply.text if hasattr(reply, "text") else str(reply.content)
        # What the real parser does: text that does not fit the schema raises.
        return self.schema.model_validate_json(text)


class JsonModel:
    """Base class for a fake that answers with JSON text from `invoke`.

    `with_structured_output` hands that text to the schema, so the code under test gets an
    object of the schema or an error, as it does from a real model (see app/structured.py)."""

    def with_structured_output(self, schema, **_):
        return _Structured(self, schema)
