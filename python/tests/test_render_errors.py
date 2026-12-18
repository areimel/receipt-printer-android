"""Render-time failures point at the element's line, and placeholders never show server folders."""

import pytest

from receipt_printer.core.markdown_parser import DesignError, MachineCode, parse_document
from receipt_printer.core.renderer import _missing_asset_text, _render_element, render_design


def test_render_errors_carry_the_elements_file_line():
    text = "---\nquality: 4\n---\n\nIntro\n\n!barcode(code128, " + "X" * 100 + ")\n"
    settings, elements = parse_document(text)

    with pytest.raises(DesignError) as caught:
        render_design(settings, elements)

    assert caught.value.line == 7
    assert "minimum scannable" in caught.value.message


def test_elements_built_in_code_raise_design_errors_without_a_line():
    with pytest.raises(ValueError, match="minimum scannable") as caught:
        _render_element(MachineCode("code128", "X" * 100), {})

    assert isinstance(caught.value, DesignError)
    assert caught.value.line is None


def test_unknown_element_types_raise_instead_of_printing_their_repr():
    class Mystery:
        line = 3

    with pytest.raises(TypeError, match="Mystery"):
        _render_element(Mystery(), {})


def test_missing_asset_placeholder_shows_only_the_file_name():
    assert _missing_asset_text("ascii art", "/srv/receiptctl/library/skull.txt") == "[missing ascii art: skull.txt]"
