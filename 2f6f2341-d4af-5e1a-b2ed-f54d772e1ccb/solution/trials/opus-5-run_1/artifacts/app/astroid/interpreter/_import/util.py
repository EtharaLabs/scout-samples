# Licensed under the LGPL: https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html
# For details: https://github.com/pylint-dev/astroid/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/astroid/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import pathlib
import sys
from functools import lru_cache
from importlib._bootstrap_external import _NamespacePath  # type: ignore[attr-defined]
from importlib.util import _find_spec_from_path  # type: ignore[attr-defined]

from astroid.const import IS_PYPY

if sys.version_info >= (3, 11):
    from importlib.machinery import NamespaceLoader
else:
    from importlib._bootstrap_external import _NamespaceLoader as NamespaceLoader


def _in_std_or_ext_lib(locations: object) -> bool:
    """Whether any of the given search locations lies in a library directory."""
    from astroid.modutils import (  # pylint: disable=import-outside-toplevel
        EXT_LIB_DIRS,
        STD_LIB_DIRS,
    )

    std_and_ext_lib_dirs = STD_LIB_DIRS.union(EXT_LIB_DIRS)
    return any(
        any(str(location).startswith(lib_dir) for lib_dir in std_and_ext_lib_dirs)
        for location in locations  # type: ignore[attr-defined]
    )


def _is_namespace_in_path(modname: str, path: str) -> bool:
    """Whether ``modname`` names a namespace package found under ``path``.

    The search starts from the given directory instead of the interpreter's
    search path, so a namespace package shadowed by an installed one of the
    same name is still recognised from the directory it was resolved from.
    """
    import importlib.machinery  # pylint: disable=import-outside-toplevel

    search_locations: list[str] | None = [path]
    found_spec = None
    for component in modname.split("."):
        if search_locations is None:
            return False
        try:
            found_spec = importlib.machinery.PathFinder.find_spec(
                component, path=search_locations
            )
        except (AttributeError, ImportError, ValueError):
            return False
        if found_spec is None:
            return False
        if found_spec.submodule_search_locations is None:
            search_locations = None
        else:
            locations = list(found_spec.submodule_search_locations)
            if _in_std_or_ext_lib(locations):
                return False
            search_locations = locations

    return (
        found_spec is not None
        and found_spec.submodule_search_locations is not None
        and found_spec.origin is None
        and (
            found_spec.loader is None or isinstance(found_spec.loader, NamespaceLoader)
        )
    )


@lru_cache(maxsize=4096)
def is_namespace(modname: str, path: str | None = None) -> bool:
    if path is not None:
        return _is_namespace_in_path(modname, path)

    if modname in sys.builtin_module_names:
        return False

    found_spec = None

    # find_spec() attempts to import parent packages when given dotted paths.
    # That's unacceptable here, so we fallback to _find_spec_from_path(), which does
    # not, but requires instead that each single parent ('astroid', 'nodes', etc.)
    # be specced from left to right.
    processed_components = []
    last_submodule_search_locations: _NamespacePath | None = None
    for component in modname.split("."):
        processed_components.append(component)
        working_modname = ".".join(processed_components)
        try:
            # Both the modname and the path are built iteratively, with the
            # path (e.g. ['a', 'a/b', 'a/b/c']) lagging the modname by one
            found_spec = _find_spec_from_path(
                working_modname, path=last_submodule_search_locations
            )
        except AttributeError:
            return False
        except ValueError:
            if modname == "__main__":
                return False
            try:
                # .pth files will be on sys.modules
                # __spec__ is set inconsistently on PyPy so we can't really on the heuristic here
                # See: https://foss.heptapod.net/pypy/pypy/-/issues/3736
                # Check first fragment of modname, e.g. "astroid", not "astroid.interpreter"
                # because of cffi's behavior
                # See: https://github.com/pylint-dev/astroid/issues/1776
                mod = sys.modules[processed_components[0]]
                return (
                    mod.__spec__ is None
                    and getattr(mod, "__file__", None) is None
                    and hasattr(mod, "__path__")
                    and not IS_PYPY
                )
            except KeyError:
                return False
            except AttributeError:
                # Workaround for "py" module
                # https://github.com/pytest-dev/apipkg/issues/13
                return False
        # PY314: When dropping support for 3.14, replace with just
        # except ModuleNotFoundError:
        except (KeyError, ModuleNotFoundError):
            # Intermediate steps might raise ModuleNotFoundError
            # For tree a > b > c.py
            # >>> from importlib.machinery import PathFinder
            # >>> PathFinder.find_spec('a.b', ['a'])
            # KeyError: 'a'

            # Repair last_submodule_search_locations
            if last_submodule_search_locations:
                last_item = last_submodule_search_locations[-1]
                # e.g. for failure example above, add 'a/b' and keep going
                # so that find_spec('a.b.c', path=['a', 'a/b']) succeeds
                assumed_location = pathlib.Path(last_item) / component
                last_submodule_search_locations.append(str(assumed_location))
            continue

        # Update last_submodule_search_locations for next iteration
        if found_spec and found_spec.submodule_search_locations:
            # But immediately return False if we can detect we are in stdlib
            # or external lib (e.g site-packages)
            if _in_std_or_ext_lib(found_spec.submodule_search_locations):
                return False
            last_submodule_search_locations = found_spec.submodule_search_locations

    return (
        found_spec is not None
        and found_spec.submodule_search_locations is not None
        and found_spec.origin is None
        and (
            found_spec.loader is None or isinstance(found_spec.loader, NamespaceLoader)
        )
    )
