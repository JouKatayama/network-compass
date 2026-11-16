from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class TsteModel(BaseModel):
    """Frozen, strict model. camelCase aliases are used only when serialising for the API."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        frozen=True,
        populate_by_name=True,
    )
