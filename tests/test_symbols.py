from __future__ import annotations

import pytest

from scipr.symbols import (
    class_descriptor,
    descriptor_for,
    escape_name,
    member_descriptor,
    method_descriptor,
    normalize_signature,
    parse_symbol,
    symbol_string,
)


def test_symbol_string_shape() -> None:
    assert symbol_string("pkg", "1.2.3", "fn().") == "scip-r cran pkg 1.2.3 fn()."


@pytest.mark.parametrize(
    ("name", "is_function", "expected"),
    [
        ("f", True, "f()."),
        ("obj", False, "obj."),
        ("na.rm", False, "`na.rm`."),
        ("print.demo", True, "`print.demo`()."),
        ("f<-", True, "`f<-`()."),
    ],
)
def test_descriptor_for(name: str, is_function: bool, expected: str) -> None:
    assert descriptor_for(name, is_function=is_function) == expected


def test_parse_package_function() -> None:
    p = parse_symbol("scip-r cran testpkg 0.1.0 zscore().")
    assert not p.is_local
    assert (p.scheme, p.manager, p.package, p.version) == ("scip-r", "cran", "testpkg", "0.1.0")
    assert p.descriptor == "zscore()."
    assert p.name == "zscore"
    assert p.is_function
    assert not p.is_external


def test_parse_package_value() -> None:
    p = parse_symbol("scip-r cran testpkg 0.1.0 CONST.")
    assert p.name == "CONST"
    assert not p.is_function


def test_parse_external_has_unknown_version() -> None:
    p = parse_symbol("scip-r cran stats . sd().")
    assert p.is_external
    assert p.package == "stats"
    assert p.name == "sd"


def test_parse_local() -> None:
    p = parse_symbol("local 7")
    assert p.is_local
    assert p.package is None
    assert p.name is None
    assert not p.is_function
    assert not p.is_external


def test_parse_unknown_shape_does_not_raise() -> None:
    p = parse_symbol("garbage")
    assert p.raw == "garbage"
    assert not p.is_local
    assert p.scheme is None


def test_parse_descriptor_with_spaces_keeps_tail() -> None:
    # Descriptors are the 5th field onwards; anything after is kept intact.
    p = parse_symbol("scip-r cran pkg 1.0 `weird name`().")
    assert p.descriptor == "`weird name`()."
    assert p.name == "weird name"


def test_parse_s4_method_descriptor() -> None:
    p = parse_symbol("scip-r cran pkg 1.0 `width,Interval-method`().")
    assert p.name == "width"
    assert p.disambiguator == "Interval"
    assert p.is_function and p.is_method and not p.is_class


def test_parse_multi_signature_method() -> None:
    p = parse_symbol("scip-r cran pkg 1.0 `combine,A,B-method`().")
    assert (p.name, p.disambiguator) == ("combine", "A,B")


def test_parse_class_descriptor() -> None:
    p = parse_symbol("scip-r cran pkg 1.0 Interval#")
    assert p.name == "Interval"
    assert p.is_class and not p.is_function and not p.is_method
    assert p.disambiguator is None


def test_plain_function_has_no_disambiguator() -> None:
    p = parse_symbol("scip-r cran pkg 1.0 f().")
    assert p.disambiguator is None and not p.is_method and not p.is_class


def test_method_and_class_descriptor_helpers() -> None:
    assert method_descriptor("show", ["Foo"]) == "`show,Foo-method`()."
    assert method_descriptor("m", ("A", "B")) == "`m,A,B-method`()."
    assert method_descriptor("[", ["Foo"]) == "`[,Foo-method`()."
    assert method_descriptor("show", []) == "show()."
    assert method_descriptor("show", [""]) == "show()."
    assert class_descriptor("Foo") == "Foo#"
    assert class_descriptor("my.class") == "`my.class`#"


def test_symbol_string_manager_keyword() -> None:
    assert (
        symbol_string("p", "1", "f().", manager="bioconductor") == "scip-r bioconductor p 1 f()."
    )
    assert symbol_string("p", ".", "f().", manager=".") == "scip-r . p . f()."


def test_parse_member_descriptors() -> None:
    m = parse_symbol("scip-r cran pkg 1.0 Counter#add().")
    assert (m.owner, m.name, m.qualified_name) == ("Counter", "add", "Counter#add")
    assert m.is_member and m.is_function and not m.is_method and not m.is_class
    f = parse_symbol("scip-r cran pkg 1.0 Counter#n.")
    assert (f.owner, f.name, f.is_function, f.is_member) == ("Counter", "n", False, True)
    assert parse_symbol("scip-r cran pkg 1.0 Foo#").owner is None


def test_method_descriptor_drops_trailing_any() -> None:
    assert method_descriptor("merge", ["A", "ANY"]) == "`merge,A-method`()."
    assert method_descriptor("merge", ["ANY", "B"]) == "`merge,ANY,B-method`()."
    assert method_descriptor("show", ["ANY"]) == "`show,ANY-method`()."
    assert normalize_signature(["A", "ANY", "ANY"]) == ("A",)


def test_member_descriptor_escapes_both_parts() -> None:
    assert member_descriptor("C", "m", is_function=True) == "C#m()."
    assert member_descriptor("C", "f", is_function=False) == "C#f."
    assert member_descriptor("Counter", "add.one", is_function=True) == "Counter#`add.one`()."
    assert member_descriptor("my.class", "n", is_function=False) == "`my.class`#n."


def test_unknown_manager_is_external_marker() -> None:
    p = parse_symbol("scip-r . stats . sd().")
    assert p.manager == "." and p.is_external


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("plain", "plain"),
        ("x_1+-$", "x_1+-$"),
        ("9lives", "9lives"),
        ("print.demo", "`print.demo`"),
        ("f<-", "`f<-`"),
        ("[", "`[`"),
        ("%in%", "`%in%`"),
        ("a b", "`a b`"),
        ("a`b", "`a``b`"),
        ("`", "````"),
        ("", "``"),
        ("café", "`café`"),
    ],
)
def test_escape_name(name: str, expected: str) -> None:
    assert escape_name(name) == expected


@pytest.mark.parametrize(
    ("descriptor", "owner", "name", "disambiguator", "kind"),
    [
        ("plain().", None, "plain", None, "function"),
        ("`print.demo`().", None, "print.demo", None, "function"),
        ("`f<-`().", None, "f<-", None, "function"),
        ("`a``b`().", None, "a`b", None, "function"),
        ("`café`.", None, "café", None, "value"),
        ("`na.rm`.", None, "na.rm", None, "value"),
        ("CONST.", None, "CONST", None, "value"),
        ("`my.class`#", None, "my.class", None, "class"),
        ("Counter#`add.one`().", "Counter", "add.one", None, "function"),
        ("`my.class`#`n.max`.", "my.class", "n.max", None, "value"),
        ("`area,A,B-method`().", None, "area", "A,B", "method"),
        ("`[,Foo-method`().", None, "[", "Foo", "method"),
        ("`[<-,Foo,numeric-method`().", None, "[<-", "Foo,numeric", "method"),
    ],
)
def test_parse_escaped_descriptors(
    descriptor: str, owner: str | None, name: str, disambiguator: str | None, kind: str
) -> None:
    p = parse_symbol(f"scip-r cran pkg 1.0 {descriptor}")
    assert (p.owner, p.name, p.disambiguator) == (owner, name, disambiguator)
    assert p.is_function == (kind in ("function", "method"))
    assert p.is_method == (kind == "method")
    assert p.is_class == (kind == "class")
    assert p.is_member == (owner is not None)
    assert p.canonical_descriptor == descriptor


@pytest.mark.parametrize(
    ("descriptor", "owner", "name", "disambiguator", "kind", "canonical"),
    [
        ("print.demo().", None, "print.demo", None, "function", "`print.demo`()."),
        ("area(A,B).", None, "area", "A,B", "method", "`area,A,B-method`()."),
        ("f<-().", None, "f<-", None, "function", "`f<-`()."),
        ("`$.theme`().", None, "$.theme", None, "function", "`$.theme`()."),
        (".hidden.", None, ".hidden", None, "value", "`.hidden`."),
        ("Counter#add().", "Counter", "add", None, "function", "Counter#add()."),
        ("Counter#add.one().", "Counter", "add.one", None, "function", "Counter#`add.one`()."),
        ("my.class#", None, "my.class", None, "class", "`my.class`#"),
        ("`f<-`(Foo).", None, "f<-", "Foo", "method", "`f<-,Foo-method`()."),
    ],
)
def test_parse_legacy_descriptors(
    descriptor: str,
    owner: str | None,
    name: str,
    disambiguator: str | None,
    kind: str,
    canonical: str,
) -> None:
    p = parse_symbol(f"scip-r cran pkg 1.0 {descriptor}")
    assert (p.owner, p.name, p.disambiguator) == (owner, name, disambiguator)
    assert p.is_function == (kind in ("function", "method"))
    assert p.is_method == (kind == "method")
    assert p.is_class == (kind == "class")
    assert p.canonical_descriptor == canonical


def test_legacy_and_escaped_spellings_parse_alike() -> None:
    old = parse_symbol("scip-r cran pkg 1.0 area(A,B).")
    new = parse_symbol("scip-r cran pkg 1.0 `area,A,B-method`().")
    assert (old.name, old.disambiguator, old.is_method) == (new.name, new.disambiguator, True)
    assert old.canonical_descriptor == new.descriptor


@pytest.mark.parametrize(
    "descriptor",
    ["`unterminated().", "`show,-method`().", "`,A-method`().", "nosuffix", "", "`a`b()."],
)
def test_odd_descriptors_do_not_raise(descriptor: str) -> None:
    p = parse_symbol(f"scip-r cran pkg 1.0 {descriptor}")
    assert p.name is not None
    assert not p.is_method
    assert p.canonical_descriptor is not None


def test_canonical_descriptor_is_none_without_descriptor() -> None:
    assert parse_symbol("local 3").canonical_descriptor is None
    assert parse_symbol("garbage").canonical_descriptor is None


@pytest.mark.parametrize("name", ["plain", "print.demo", "f<-", "[[", "a`b", "café", "$.theme"])
def test_builders_round_trip(name: str) -> None:
    def parse(descriptor: str) -> tuple[str | None, str | None, str | None]:
        p = parse_symbol(symbol_string("pkg", "1.0", descriptor))
        assert p.canonical_descriptor == descriptor
        return p.owner, p.name, p.disambiguator

    assert parse(descriptor_for(name, is_function=True)) == (None, name, None)
    assert parse(descriptor_for(name, is_function=False)) == (None, name, None)
    assert parse(class_descriptor(name)) == (None, name, None)
    assert parse(member_descriptor(name, name, is_function=True)) == (name, name, None)
    assert parse(member_descriptor("R6.Cls", name, is_function=False)) == ("R6.Cls", name, None)
    assert parse(method_descriptor(name, ["A", "B"])) == (None, name, "A,B")
