from enum import Enum
from typing import TypeVar

from sqlalchemy import Enum as SAEnum

E = TypeVar("E", bound=Enum)


def enum_column(enum_cls: type[E], name: str) -> SAEnum:
    """Non-native enum with a CHECK constraint, safe for portable migrations."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        length=40,
        create_constraint=True,
        validate_strings=True,
    )
