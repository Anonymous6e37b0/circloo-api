from typing import Annotated, Any, TypeVar

from pydantic import BeforeValidator, GetCoreSchemaHandler
from pydantic_core.core_schema import CoreSchema

_CLS = TypeVar("_CLS", bound=type)

def _flag_validator(v: Any) -> bool:
    if v is not None:
        raise ValueError("flag fields must not have a value")
    return True

Flag = Annotated[bool, BeforeValidator(_flag_validator)]


def use_schema(schema: CoreSchema):
    def decorator(cls: _CLS) -> _CLS:
        @classmethod
        def __get_pydantic_core_schema__(cls: type, source_type: type, handler: GetCoreSchemaHandler):
            return schema
        cls.__get_pydantic_core_schema__ = __get_pydantic_core_schema__
        return cls
    return decorator
