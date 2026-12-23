# Licensed under the LGPL: https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html
# For details: https://github.com/pylint-dev/astroid/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/astroid/blob/main/CONTRIBUTORS.txt

"""
Astroid hooks for ctypes module.

Inside the ctypes module, the value class is defined inside
the C coded module _ctypes.
Thus astroid doesn't know that the value member is a builtin type
among float, int, bytes or str.
"""

import sys

from astroid import nodes
from astroid.brain.helpers import register_module_extender
from astroid.builder import parse
from astroid.manager import AstroidManager

#: Source for the default of the byte character type (a zero byte).
DEFAULT_BYTE = "b'\\x00'"
#: Source for the default of the wide character type (a zero character).
DEFAULT_CHAR = "'\\x00'"


def enrich_ctypes_redefined_types() -> nodes.Module:
    """
    For each ctypes redefined types, overload 'value' and '_type_' members
    definition.

    Overloading 'value' is mandatory otherwise astroid cannot infer the correct type for it.
    Overloading '_type_' is necessary because the class definition made here replaces the original
    one, in which '_type_' member is defined. Luckily those original class definitions are very short
    and contain only the '_type_' member definition.
    """
    # The default of the ``value`` parameter is the value a constructor of
    # that type returns when called with no argument.
    c_class_to_type = (
        ("c_byte", "int", "b", "0"),
        ("c_char", "bytes", "c", DEFAULT_BYTE),
        ("c_double", "float", "d", "0.0"),
        ("c_float", "float", "f", "0.0"),
        ("c_int", "int", "i", "0"),
        ("c_int16", "int", "h", "0"),
        ("c_int32", "int", "i", "0"),
        ("c_int64", "int", "l", "0"),
        ("c_int8", "int", "b", "0"),
        ("c_long", "int", "l", "0"),
        ("c_longdouble", "float", "g", "0.0"),
        ("c_longlong", "int", "l", "0"),
        ("c_short", "int", "h", "0"),
        ("c_size_t", "int", "L", "0"),
        ("c_ssize_t", "int", "l", "0"),
        ("c_ubyte", "int", "B", "0"),
        ("c_uint", "int", "I", "0"),
        ("c_uint16", "int", "H", "0"),
        ("c_uint32", "int", "I", "0"),
        ("c_uint64", "int", "L", "0"),
        ("c_uint8", "int", "B", "0"),
        ("c_ulong", "int", "L", "0"),
        ("c_ulonglong", "int", "L", "0"),
        ("c_ushort", "int", "H", "0"),
        ("c_wchar", "str", "u", DEFAULT_CHAR),
    )

    src = ["""
from _ctypes import _SimpleCData

class c_bool(_SimpleCData):
    def __init__(self, value=False):
        self.value = bool(value)
        self._type_ = '?'
    """]

    for c_type, builtin_type, type_code, default in c_class_to_type:
        src.append(f"""
class {c_type}(_SimpleCData):
    def __init__(self, value={default}):
        self.value = {builtin_type}(value)
        self._type_ = '{type_code}'
        """)

    return parse("\n".join(src))


def register(manager: AstroidManager) -> None:
    if not hasattr(sys, "pypy_version_info"):
        # No need of this module in pypy where everything is written in python
        register_module_extender(manager, "ctypes", enrich_ctypes_redefined_types)
