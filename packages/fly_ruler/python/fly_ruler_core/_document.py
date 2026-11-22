"""持久化文档中动态命名的只读字段及其 JSON 投影。"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated

from pydantic import AfterValidator, WrapSerializer

type _Fields[T] = Annotated[
    Mapping[str, T],
    AfterValidator(MappingProxyType),
    WrapSerializer(lambda value, serialize: serialize(dict(value))),
]
