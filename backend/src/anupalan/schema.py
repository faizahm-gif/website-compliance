"""Print the contract as one JSON Schema document, for TypeScript generation.

Optional fields (`X | None = None`) are emitted as optional and non-nullable:
the API serialises with `exclude_none=True`, so the frontend sees `field?: X`.
"""

import json

from pydantic.json_schema import GenerateJsonSchema, models_json_schema
from pydantic_core import core_schema

from anupalan.contract import CONTRACT_MODELS


class OmitNone(GenerateJsonSchema):
    def field_title_should_be_set(self, schema) -> bool:
        return False

    def nullable_schema(self, schema: core_schema.NullableSchema):
        return self.generate_inner(schema["schema"])

    def default_schema(self, schema: core_schema.WithDefaultSchema):
        result = super().default_schema(schema)
        if result.get("default", ...) is None:
            del result["default"]
        return result


def contract_schema() -> dict:
    _, schema = models_json_schema(
        [(model, "serialization") for model in CONTRACT_MODELS],
        by_alias=True,
        schema_generator=OmitNone,
    )
    return {"title": "Contract", **schema}


if __name__ == "__main__":
    print(json.dumps(contract_schema(), indent=2))
