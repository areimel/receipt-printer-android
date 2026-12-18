from pathlib import Path

import pytest
from PIL import ImageOps

from receipt_printer.core.markdown_parser import (
    AsciiArt,
    Divider,
    FigletBanner,
    Heading,
    ListBlock,
    Paragraph,
    TextRun,
    parse_body,
    parse_design,
    parse_inline,
)
from receipt_printer.core.renderer import _render_element, render_design


def _ink_bbox(image):
    return ImageOps.invert(image.convert("L")).getbbox()


def test_inline_markers_become_ordered_runs():
    runs = parse_inline(
        "plain **bold** *italic* ***both*** ++under++ ~~strike~~ `code` ==inverse== end"
    )

    assert [(run.text, run.styles) for run in runs] == [
        ("plain ", frozenset()),
        ("bold", frozenset({"bold"})),
        (" ", frozenset()),
        ("italic", frozenset({"italic"})),
        (" ", frozenset()),
        ("both", frozenset({"bold", "italic"})),
        (" ", frozenset()),
        ("under", frozenset({"underline"})),
        (" ", frozenset()),
        ("strike", frozenset({"strikethrough"})),
        (" ", frozenset()),
        ("code", frozenset({"code"})),
        (" ", frozenset()),
        ("inverse", frozenset({"inverse"})),
        (" end", frozenset()),
    ]
    assert parse_inline("unmatched ** marker") == [TextRun("unmatched ** marker")]


def test_text_figlet_heading_and_divider_directives():
    elements = parse_body(
        "!text(font=serif,size=18,align=center,inverse=true): Hello **world**\n\n"
        "!figlet(font=slant): DEMO\n\n## Section\n\n"
        "!divider(style=single)\n\n!divider(style=dashed)"
    )

    paragraph = elements[0]
    assert isinstance(paragraph, Paragraph)
    assert (paragraph.font_family, paragraph.font_size, paragraph.align, paragraph.inverse) == (
        "serif", 18, "center", True
    )
    assert paragraph.runs[-1] == TextRun("world", frozenset({"bold"}))
    assert elements[1] == FigletBanner("DEMO", "slant")
    assert elements[2] == Heading("Section", 2)
    assert elements[3:] == [Divider("single"), Divider("dashed")]


def test_lists_are_grouped_by_marker_kind_and_keep_inline_styles():
    elements = parse_body(
        "- plain\n- **bold**\n\n1. first\n2. second\n\n"
        "- [ ] todo\n- [x] done"
    )

    assert [(element.ordered, element.task) for element in elements] == [
        (False, False), (True, False), (False, True)
    ]
    assert elements[0].items[1].runs == [TextRun("bold", frozenset({"bold"}))]
    assert [item.checked for item in elements[2].items] == [False, True]


def test_art_path_prefers_design_directory_and_falls_back_to_working_directory(tmp_path, monkeypatch):
    design_dir = tmp_path / "design"
    design_dir.mkdir()
    (design_dir / "art.txt").write_text("local", encoding="utf-8")
    (design_dir / "page.md").write_text("!art(art.txt)", encoding="utf-8")

    _, elements = parse_design(str(design_dir / "page.md"))
    assert elements == [AsciiArt(str(design_dir / "art.txt"))]

    cwd_art = tmp_path / "legacy.txt"
    cwd_art.write_text("legacy", encoding="utf-8")
    (design_dir / "page.md").write_text("!art(legacy.txt)", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    _, elements = parse_design(str(design_dir / "page.md"))
    assert Path(elements[0].filepath) == cwd_art


@pytest.mark.parametrize("alignment", ["left", "center", "right"])
def test_paragraph_alignment_is_visible(alignment):
    settings = {"font_family": "mono", "font_size": 24}
    image = _render_element(Paragraph(text="alignment", align=alignment), settings)
    bbox = _ink_bbox(image)

    assert image.mode == "1"
    assert image.width == 384
    assert bbox is not None
    if alignment == "left":
        assert bbox[0] < 20
    elif alignment == "center":
        assert abs(((bbox[0] + bbox[2]) / 2) - 192) < 4
    else:
        assert bbox[2] > 364


def test_inverse_font_size_and_all_inline_styles_render():
    settings = {"font_family": "sans", "font_size": 24}
    styles = ["bold", "italic", "underline", "strikethrough", "code", "inverse"]
    runs = [TextRun(style, frozenset({style})) for style in styles]
    image = _render_element(Paragraph(runs=runs, text=" ".join(styles)), settings)
    inverse = _render_element(Paragraph(text="INVERSE", inverse=True), settings)
    small = _render_element(Paragraph(text="size", font_size=14), settings)
    large = _render_element(Paragraph(text="size", font_size=30), settings)

    assert image.mode == "1" and image.width == 384 and _ink_bbox(image)
    assert inverse.getpixel((0, 0)) == 0
    assert large.height > small.height


def test_list_and_divider_renderers_are_distinct_and_monochrome():
    settings = {"font_family": "mono", "font_size": 20}
    lists = parse_body("- item\n\n1. item\n\n- [ ] item\n- [x] item")
    list_images = [_render_element(element, settings) for element in lists]
    dividers = [_render_element(Divider(style), settings) for style in ("single", "double", "dashed", "dotted", "stars")]

    assert all(image.mode == "1" and image.width == 384 for image in list_images + dividers)
    assert len({image.tobytes() for image in list_images}) == 3
    assert len({image.tobytes() for image in dividers}) == 5


def test_mixed_document_renders_at_printer_width():
    elements = parse_body("# TITLE\n\n## Heading\n\nPlain **bold** text.\n\n- one\n- two\n\n---")
    image = render_design({"font_family": "mono", "font_size": 24, "figlet_font": "banner"}, elements)

    assert image.mode == "1"
    assert image.width == 384
    assert _ink_bbox(image) is not None
