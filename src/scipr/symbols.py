"""Helpers for scip-r's symbol-string convention.

SCIP treats the symbol string as opaque. scip-r uses this shape for
package-level and external symbols::

    scip-r <manager> <package> <version> <descriptor>

``<manager>`` is ``cran``, ``bioconductor``, ``r`` (ships with R) or ``.``
when unknown (external references seen only from source). ``<version>`` is
``.`` when unknown. ``<descriptor>`` is one of

- ``N().`` for functions,
- ``N.`` for other top-level objects,
- ``N#`` for classes (S4, reference and R6),
- ``C#N().`` / ``C#N.`` for R6 and reference-class methods and fields,
- ```generic,Class1,Class2-method`().`` for S4 methods, named as R's own
  documentation names them; trailing ``ANY`` classes are dropped so
  ``merge(A)`` and ``merge(A,ANY)`` agree.

Each ``N`` and ``C`` follows SCIP's identifier grammar: a name made only of
ASCII letters, digits and ``_+-$`` is written bare, any other is wrapped in
backticks with inner backticks doubled (```print.demo`().``,
```f<-`().``). The builders below take plain R names and do the quoting;
:func:`parse_symbol` undoes it. Indexes written before this spelling
(``print.demo().``, ``area(A,B).``) are still parsed.

Locals use SCIP's own ``local N`` convention and are only meaningful within
one document.
"""

from __future__ import annotations

import string
from collections.abc import Sequence
from dataclasses import dataclass

SCHEME = "scip-r"
MANAGER = "cran"
UNKNOWN_VERSION = "."
UNKNOWN_MANAGER = "."

_SIMPLE_CHARS = frozenset(string.ascii_letters + string.digits + "_+-$")
_METHOD_SUFFIX = "-method"


@dataclass(frozen=True)
class ParsedSymbol:
    """Structured view of a scip-r symbol string."""

    raw: str
    is_local: bool
    scheme: str | None = None
    manager: str | None = None
    package: str | None = None
    version: str | None = None
    descriptor: str | None = None

    def _split(self) -> tuple[str | None, str, str | None, str] | None:
        """``(owner, name, disambiguator, suffix)`` or None for locals/unknown.

        ``suffix`` is ``().``, ``.`` or ``#``, or empty when the descriptor
        has none of those shapes (its whole text is then the name).
        """
        if self.descriptor is None:
            return None
        return _scan_descriptor(self.descriptor) or _split_legacy(self.descriptor)

    @property
    def qualified_name(self) -> str | None:
        """Plain name with any ``Owner#`` prefix kept (``Counter#add``)."""
        parts = self._split()
        if parts is None:
            return None
        owner, name = parts[0], parts[1]
        return name if owner is None else f"{owner}#{name}"

    @property
    def name(self) -> str | None:
        """Plain R name: quoting, suffix, disambiguator and owner stripped."""
        parts = self._split()
        return None if parts is None else parts[1]

    @property
    def owner(self) -> str | None:
        """Owning class of an R6/RC member (``Counter`` in ``Counter#add().``)."""
        parts = self._split()
        return None if parts is None else parts[0]

    @property
    def disambiguator(self) -> str | None:
        """S4 method signature (``A,B`` for ```area,A,B-method`().``), else None."""
        parts = self._split()
        return None if parts is None else parts[2]

    @property
    def is_function(self) -> bool:
        parts = self._split()
        return parts is not None and parts[3] == "()."

    @property
    def is_method(self) -> bool:
        """S4 method."""
        return self.is_function and self.disambiguator is not None

    @property
    def is_member(self) -> bool:
        """R6 / reference-class method or field (``Class#name``)."""
        return self.owner is not None

    @property
    def is_class(self) -> bool:
        parts = self._split()
        return parts is not None and parts[3] == "#"

    @property
    def is_external(self) -> bool:
        """True for references whose defining package was not indexed."""
        return not self.is_local and self.version == UNKNOWN_VERSION

    @property
    def canonical_descriptor(self) -> str | None:
        """The descriptor in the current spelling (``print.demo().`` becomes
        ```print.demo`().``). A descriptor of no known shape is returned as is."""
        parts = self._split()
        if parts is None:
            return None
        owner, name, disambiguator, suffix = parts
        if suffix == "":
            return self.descriptor
        if suffix == "#":
            return class_descriptor(name)
        is_function = suffix == "()."
        if owner is not None:
            return member_descriptor(owner, name, is_function=is_function)
        if disambiguator is not None:
            return method_descriptor(name, disambiguator.split(","))
        return descriptor_for(name, is_function=is_function)


def symbol_string(
    package: str,
    version: str,
    descriptor: str,
    *,
    manager: str = MANAGER,
    scheme: str = SCHEME,
) -> str:
    """Build a package-level symbol string in scip-r's convention."""
    return f"{scheme} {manager} {package} {version} {descriptor}"


def escape_name(name: str) -> str:
    """Spell ``name`` as a SCIP identifier: bare when it has only ASCII
    letters, digits and ``_+-$``, otherwise in backticks with any backtick
    inside doubled."""
    if name and all(c in _SIMPLE_CHARS for c in name):
        return name
    return "`" + name.replace("`", "``") + "`"


def descriptor_for(name: str, *, is_function: bool) -> str:
    return escape_name(name) + ("()." if is_function else ".")


def normalize_signature(signature: Sequence[str]) -> tuple[str, ...]:
    """Drop trailing ``ANY`` classes (R pads them in its method tables)."""
    sig = list(signature)
    while len(sig) > 1 and sig[-1] == "ANY":
        sig.pop()
    return tuple(sig)


def method_descriptor(generic: str, signature: Sequence[str]) -> str:
    """Descriptor for an S4 method: ```generic,Class1,Class2-method`().``"""
    classes = ",".join(normalize_signature(signature))
    if not classes:
        return descriptor_for(generic, is_function=True)
    return descriptor_for(f"{generic},{classes}{_METHOD_SUFFIX}", is_function=True)


def class_descriptor(name: str) -> str:
    return escape_name(name) + "#"


def member_descriptor(owner: str, name: str, *, is_function: bool) -> str:
    """Descriptor for an R6/RC member: ``Owner#name().`` or ``Owner#name.``"""
    return class_descriptor(owner) + descriptor_for(name, is_function=is_function)


def _scan_identifier(text: str, start: int) -> tuple[str, int] | None:
    """Read one identifier at ``start``: ``(plain name, end)``, or None."""
    if text.startswith("`", start):
        pieces = []
        pos = start + 1
        while True:
            close = text.find("`", pos)
            if close < 0:
                return None
            pieces.append(text[pos:close])
            if not text.startswith("`", close + 1):
                break
            pieces.append("`")
            pos = close + 2
        name = "".join(pieces)
        return (name, close + 1) if name else None
    end = start
    while end < len(text) and text[end] in _SIMPLE_CHARS:
        end += 1
    return (text[start:end], end) if end > start else None


def _scan_descriptor(descriptor: str) -> tuple[str | None, str, str | None, str] | None:
    """Split a descriptor in the current spelling, or None if it is not one."""
    first = _scan_identifier(descriptor, 0)
    if first is None:
        return None
    name, end = first
    suffix = descriptor[end:]
    if suffix in ("#", "."):
        return None, name, None, suffix
    if suffix == "().":
        generic, comma, classes = name.partition(",")
        if comma and generic and classes.endswith(_METHOD_SUFFIX):
            classes = classes.removesuffix(_METHOD_SUFFIX)
            if classes:
                return None, generic, classes, suffix
        return None, name, None, suffix
    if not suffix.startswith("#"):
        return None
    member = _scan_identifier(descriptor, end + 1)
    if member is None:
        return None
    member_name, member_end = member
    suffix = descriptor[member_end:]
    if suffix not in ("().", "."):
        return None
    return name, member_name, None, suffix


def _split_legacy(descriptor: str) -> tuple[str | None, str, str | None, str]:
    """Split a descriptor written before names were escaped: ``name(Sig).``,
    ``name().``, ``name.``, ``name#``, ``Owner#name().``, ``Owner#name.``."""
    disambiguator = None
    open_paren = descriptor.rfind("(")
    if (
        descriptor.endswith(").")
        and open_paren >= 0
        and ")" not in descriptor[open_paren + 1 : -2]
    ):
        qualified = descriptor[:open_paren]
        disambiguator = descriptor[open_paren + 1 : -2] or None
        suffix = "()."
    elif descriptor.endswith((".", "#")):
        qualified, suffix = descriptor[:-1], descriptor[-1]
    else:
        qualified, suffix = descriptor, ""
    owner, hash_, name = qualified.rpartition("#")
    if not hash_:
        return None, _strip_backticks(name), disambiguator, suffix
    return _strip_backticks(owner), _strip_backticks(name), disambiguator, suffix


def _strip_backticks(name: str) -> str:
    if len(name) >= 2 and name.startswith("`") and name.endswith("`"):
        return name[1:-1]
    return name


def parse_symbol(symbol: str) -> ParsedSymbol:
    """Parse a symbol string. Never raises; unknown shapes come back with
    only ``raw`` and ``is_local`` populated."""
    if symbol.startswith("local "):
        return ParsedSymbol(raw=symbol, is_local=True)
    parts = symbol.split(" ", 4)
    if len(parts) != 5:
        return ParsedSymbol(raw=symbol, is_local=False)
    scheme, manager, package, version, descriptor = parts
    return ParsedSymbol(
        raw=symbol,
        is_local=False,
        scheme=scheme,
        manager=manager,
        package=package,
        version=version,
        descriptor=descriptor,
    )
