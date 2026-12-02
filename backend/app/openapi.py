"""The OpenAPI schema, with the server-sent events added.

FastAPI only describes request and response bodies, so the events of the two streams
(`chat.events`, `jobs.schemas`) are added to `components.schemas` here. `python -m app.openapi`
prints the result; CI compares it with the frontend's Zod schemas.
"""

import json
import sys

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from pydantic import TypeAdapter

from app.chat.events import StreamEvent
from app.jobs.schemas import JobEvent

REF = "#/components/schemas/{model}"


def build_openapi(app: FastAPI) -> dict:
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    stream = TypeAdapter(StreamEvent).json_schema(ref_template=REF)
    components.update(stream.pop("$defs", {}))
    components["StreamEvent"] = stream
    components["JobEvent"] = JobEvent.model_json_schema(ref_template=REF)
    app.openapi_schema = schema
    return schema


if __name__ == "__main__":
    from app.main import app

    json.dump(build_openapi(app), sys.stdout, indent=2, sort_keys=True)
