"""Design errors and elements carry 1-based line numbers from the top of the file."""

import pytest

from receipt_printer.core.markdown_parser import (
    DesignError,
    parse_body,
    parse_design,
    parse_document,
)


def test_design_error_keeps_the_line_prefix_format():
    error = DesignError("bad thing", line=7)

    assert isinstance(error, ValueError)
    assert (error.message, error.line) == ("bad thing", 7)
    assert str(error) == "line 7: bad thing"
    assert str(DesignError("no line here")) == "no line here"


def test_body_errors_count_frontmatter_and_the_blank_lines_after_it():
    text = "---\nquality: 4\n---\n\n\n!divider(style=wavy)\n"

    with pytest.raises(DesignError) as caught:
        parse_document(text)

    assert caught.value.line == 6
    assert str(caught.value).startswith("line 6: unknown divider style 'wavy'")


def test_body_errors_without_frontmatter_count_from_the_first_line():
    with pytest.raises(DesignError) as caught:
        parse_document("Intro\n\n!qr()\n")

    assert caught.value.line == 3


def test_parse_body_alone_counts_from_its_own_first_line():
    with pytest.raises(DesignError) as caught:
        parse_body("ok\n\n!qr()")

    assert caught.value.line == 3


def test_crlf_line_endings_keep_file_line_numbers():
    text = "---\r\nquality: 4\r\n---\r\n\r\nHello\r\n\r\n!barcode(upca, 1)\r\n"

    with pytest.raises(DesignError) as caught:
        parse_document(text)

    assert caught.value.line == 7


def test_utf8_bom_from_windows_editors_does_not_hide_the_frontmatter(tmp_path):
    design = tmp_path / "bom.md"
    design.write_bytes("\ufeff---\nfont_size: 18\n---\n\nHello\n".encode("utf-8"))

    settings, elements = parse_design(str(design))

    assert settings["font_size"] == 18
    assert [element.text for element in elements] == ["Hello"]


def test_yaml_syntax_errors_point_into_the_frontmatter():
    text = "---\nquality: 5\nspeed: [1,\nenergy: 3\n---\n\nbody\n"

    with pytest.raises(DesignError) as caught:
        parse_document(text)

    assert caught.value.line == 5
    assert caught.value.message.startswith("invalid YAML frontmatter")


def test_bad_frontmatter_values_point_at_their_key():
    with pytest.raises(DesignError) as caught:
        parse_document("---\nquality: 5\nfont_family: comic\n---\n\nHi\n")

    assert caught.value.line == 3
    assert "unknown font family 'comic'" in caught.value.message


def test_every_element_records_the_file_line_where_it_starts():
    text = (
        "---\nquality: 4\n---\n\n"          # lines 1-4
        "# TITLE\n\n"                       # line 5
        "First line\nsecond line\n\n"       # lines 7-8
        "> quote one\n> quote two\n\n"      # lines 10-11
        "- a\n- b\n\n"                      # lines 13-14
        "```\ncode\n```\n\n"                # lines 16-18
        "!divider(style=dashed)\n"          # line 20
    )

    _, elements = parse_document(text)

    assert [(type(element).__name__, element.line) for element in elements] == [
        ("FigletBanner", 5),
        ("Paragraph", 7),
        ("BlockQuote", 10),
        ("ListBlock", 13),
        ("CodeBlock", 16),
        ("Divider", 20),
    ]


def test_parse_design_and_parse_document_agree(tmp_path):
    design = tmp_path / "page.md"
    design.write_text("---\nfont_size: 18\n---\n\n## Title\n", encoding="utf-8")

    from_file = parse_design(str(design))
    from_text = parse_document(design.read_text(encoding="utf-8"), base_dir=tmp_path)

    assert from_file == from_text
    assert from_file[1][0].line == 5


@pytest.mark.parametrize(
    "key,value",
    [
        ("quality", 0), ("quality", 6), ("speed", 7), ("speed", 33), ("energy", -1),
        ("energy", 65536), ("quality", "high"), ("speed", "true"), ("energy", 2.5),
    ],
)
def test_out_of_range_print_settings_fail_at_parse_time_on_their_line(key, value):
    text = f"---\nfont_size: 20\n{key}: {value}\n---\n\nHello\n"

    with pytest.raises(DesignError) as caught:
        parse_document(text)

    assert caught.value.line == 3
    assert caught.value.message.startswith(key)


def test_print_settings_are_normalized_to_whole_numbers():
    settings, _ = parse_document("---\nquality: '3'\nspeed: 20\nenergy: 30000\n---\n")

    assert (settings["quality"], settings["speed"], settings["energy"]) == (3, 20, 30000)


def test_energy_outside_the_protocol_range_is_a_design_error():
    with pytest.raises(DesignError) as caught:
        parse_document("---\nenergy: 70000\n---\n\nHi\n")

    assert caught.value.line == 2
    assert caught.value.message.startswith("energy")
