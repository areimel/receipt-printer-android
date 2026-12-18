"""!image(path[, width=N, dither=MODE]) puts a dithered picture into a design."""

import pytest
from PIL import Image, ImageOps

from receipt_printer.core.markdown_parser import DesignError, ImageBlock, parse_body, parse_document
from receipt_printer.core.renderer import BOTTOM_PADDING, TOP_PADDING, _render_element, pad_for_print, render_design


def _ink_bbox(image):
    return ImageOps.invert(image.convert("L")).getbbox()


@pytest.fixture
def picture(tmp_path):
    path = tmp_path / "logo.png"
    image = Image.new("L", (100, 50), 255)
    image.paste(0, (10, 10, 90, 40))
    image.save(path)
    return path


def test_image_directive_parses_path_and_options(tmp_path, picture):
    elements = parse_body("!image(logo.png)\n\n!image(logo.png, width=192, dither=ordered)", base_dir=tmp_path)

    assert elements == [ImageBlock(str(picture)), ImageBlock(str(picture), 192, "ordered")]
    assert [element.line for element in elements] == [1, 3]


@pytest.mark.parametrize(
    "options,expected",
    [("width=8", "width"), ("width=wide", "width"), ("dither=halftone", "dither"), ("colour=red", "unknown directive option")],
)
def test_bad_image_options_name_the_line(options, expected):
    with pytest.raises(DesignError) as caught:
        parse_document(f"---\nquality: 5\n---\n\n!image(logo.png, {options})")

    assert caught.value.line == 5
    assert expected in caught.value.message


def test_image_paths_are_sandboxed_on_the_web(tmp_path):
    with pytest.raises(DesignError, match="stay inside the library"):
        parse_document("!image(../escape.png)", base_dir=tmp_path, asset_roots=[tmp_path])


def test_full_width_picture_renders_at_printer_width(picture):
    image = _render_element(ImageBlock(str(picture)), {})

    assert image.mode == "1"
    assert image.size == (384, 192)


def test_narrow_picture_is_centered_in_the_design(picture):
    design = render_design({}, [ImageBlock(str(picture), width=192, dither="threshold")])
    left, _, right, _ = _ink_bbox(design)

    assert design.width == 384
    assert abs((left + right) / 2 - 192) <= 2


def test_missing_picture_renders_a_placeholder_instead_of_failing(tmp_path):
    image = _render_element(ImageBlock(str(tmp_path / "gone.png")), {})

    assert image.mode == "1"
    assert image.width == 384
    assert _ink_bbox(image) is not None


def test_unreadable_picture_is_a_design_error_on_its_line(tmp_path):
    (tmp_path / "notes.png").write_text("not a picture", encoding="utf-8")
    settings, elements = parse_document("Intro\n\n!image(notes.png)", base_dir=tmp_path)

    with pytest.raises(DesignError) as caught:
        render_design(settings, elements)

    assert caught.value.line == 3


def test_pad_for_print_adds_the_design_margins():
    padded = pad_for_print(Image.new("1", (384, 100), 0))

    assert padded.mode == "1"
    assert padded.size == (384, 100 + TOP_PADDING + BOTTOM_PADDING)


def test_sliver_picture_is_a_design_error_on_its_line(tmp_path):
    Image.new("L", (4, 400), 128).save(tmp_path / "sliver.gif")
    settings, elements = parse_document("Hello\n\n!image(sliver.gif)\n", base_dir=tmp_path)

    with pytest.raises(DesignError) as caught:
        render_design(settings, elements)

    assert caught.value.line == 3
    assert "too tall to print" in str(caught.value)
