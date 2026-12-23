# Licensed under the LGPL: https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html
# For details: https://github.com/pylint-dev/astroid/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/astroid/blob/main/CONTRIBUTORS.txt

"""Astroid hooks for the concrete dtype classes of numpy 2.

numpy attaches these classes to its own module at import time rather than
declaring them in source, so astroid cannot see them without help. Each of
them carries its own constructor parameters rather than the generic
``numpy.dtype`` ones.
"""

from __future__ import annotations

from astroid.brain.brain_numpy_utils import numpy_version_2_or_later
from astroid.brain.helpers import register_module_extender
from astroid.builder import parse
from astroid.manager import AstroidManager
from astroid.nodes.scoped_nodes import Module

NUMPY_DTYPE_CLASSES: tuple[str, ...] = (
    "BoolDType",
    "Int8DType",
    "ByteDType",
    "UInt8DType",
    "UByteDType",
    "Int16DType",
    "ShortDType",
    "UInt16DType",
    "UShortDType",
    "Int32DType",
    "IntDType",
    "UInt32DType",
    "UIntDType",
    "Int64DType",
    "LongLongDType",
    "UInt64DType",
    "ULongLongDType",
    "LongDType",
    "ULongDType",
    "Float16DType",
    "Float32DType",
    "Float64DType",
    "LongDoubleDType",
    "Complex64DType",
    "Complex128DType",
    "CLongDoubleDType",
    "ObjectDType",
    "BytesDType",
    "StrDType",
    "VoidDType",
    "DateTime64DType",
    "TimeDelta64DType",
    "StringDType",
)
"""The family of concrete dtype classes this brain covers."""

#: The constructor parameters each class takes, beyond the instance parameter.
_DTYPE_PARAMETERS: dict[str, str] = {
    "BytesDType": "size=0",
    "StrDType": "size=0",
    "VoidDType": "size=0",
    "DateTime64DType": "unit=None",
    "TimeDelta64DType": "unit=None",
    "StringDType": "*, na_object=None, coerce=True",
}


def _dtype_classes_source() -> str:
    """Return the source declaring every concrete dtype class."""
    sources = ["import numpy"]
    for class_name in NUMPY_DTYPE_CLASSES:
        parameters = _DTYPE_PARAMETERS.get(class_name)
        signature = "self" if parameters is None else f"self, {parameters}"
        sources.append(
            f"""
class {class_name}(numpy.dtype):
    def __init__({signature}):
        pass
"""
        )
    return "\n".join(sources)


def numpy_core_dtypes_transform() -> Module:
    return parse(_dtype_classes_source())


def register(manager: AstroidManager) -> None:
    if not numpy_version_2_or_later():
        return
    register_module_extender(manager, "numpy.dtypes", numpy_core_dtypes_transform)
    register_module_extender(manager, "numpy", numpy_core_dtypes_transform)
