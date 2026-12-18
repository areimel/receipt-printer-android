"""Pictures become safe, upright, 1-bit bitmaps for the 384-dot printer."""

import io

import pytest
from PIL import Image

from receipt_printer.core import images


def _encoded(image, fmt="PNG", **params):
    buffer = io.BytesIO()
    image.save(buffer, fmt, **params)
    buffer.seek(0)
    return buffer


def _black_fraction(image):
    return image.convert("L").histogram()[0] / (image.width * image.height)


def _horizontal_gradient(width=384, height=64):
    """Dark on the left, light on the right."""
    return Image.linear_gradient("L").rotate(90, expand=True).resize((width, height))


@pytest.mark.parametrize("mode", images.DITHER_MODES)
def test_every_dither_mode_returns_a_same_size_one_bit_image(mode):
    gradient = _horizontal_gradient()

    result = images.dither(gradient, mode)

    assert result.mode == "1"
    assert result.size == gradient.size
    assert images.dither(gradient, mode).tobytes() == result.tobytes()


@pytest.mark.parametrize("mode", images.DITHER_MODES)
def test_dithering_preserves_tone(mode):
    result = images.dither(_horizontal_gradient(), mode)

    assert _black_fraction(result.crop((0, 0, 96, 64))) > 0.8
    assert _black_fraction(result.crop((288, 0, 384, 64))) < 0.2
    if mode != "threshold":
        assert 0.3 < _black_fraction(images.dither(Image.new("L", (64, 64), 128), mode)) < 0.7


def test_atkinson_is_the_default_dither():
    assert images.DEFAULT_DITHER == "atkinson"
    assert images.PhotoOptions().dither == "atkinson"


def test_unknown_dither_mode_is_rejected():
    with pytest.raises(ValueError, match="dither"):
        images.dither(Image.new("L", (8, 8)), "halftone")


def test_load_image_turns_transparency_white_not_black():
    source = _encoded(Image.new("RGBA", (10, 10), (0, 0, 0, 0)))

    assert images.load_image(source).getpixel((5, 5)) == 255


def test_load_image_applies_the_phones_orientation_flag():
    exif = Image.Exif()
    exif[0x0112] = 6  # "rotate 90° clockwise to display"
    source = _encoded(Image.new("L", (40, 20), 255), "JPEG", exif=exif)

    assert images.load_image(source).size == (20, 40)


def test_load_image_refuses_formats_outside_the_allowlist():
    eps = io.BytesIO(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\nshowpage\n")

    with pytest.raises(images.ImageLoadError, match="PNG, JPEG, GIF, WebP, or BMP"):
        images.load_image(eps)


def test_load_image_enforces_the_pixel_cap(monkeypatch):
    monkeypatch.setattr(images, "MAX_SOURCE_PIXELS", 100)

    with pytest.raises(images.ImageLoadError, match="too large"):
        images.load_image(_encoded(Image.new("L", (20, 20), 255)))


def test_full_resolution_phone_photos_fit_under_the_cap():
    # 8064x6048 = 48.8 MP, a full-resolution photo from a current flagship phone.
    source = _encoded(Image.new("1", (8064, 6048), 1))

    assert images.load_image(source).size == (8064, 6048)


@pytest.mark.parametrize("rotate,size", [(0, (384, 192)), (90, (384, 768)), (180, (384, 192)), (270, (384, 768))])
def test_render_photo_turns_then_fits_the_target_width(rotate, size):
    result = images.render_photo(Image.new("L", (400, 200), 200), images.PhotoOptions(rotate=rotate))

    assert result.mode == "1"
    assert result.size == size


def test_render_photo_rotation_is_clockwise():
    photo = Image.new("L", (40, 20), 255)
    photo.paste(0, (0, 0, 10, 10))  # dark block in the top-left corner

    result = images.render_photo(
        photo, images.PhotoOptions(rotate=90, autocontrast=False, dither="threshold", width=20)
    )

    # A clockwise quarter turn moves the top-left corner to the top-right.
    assert result.getpixel((19, 0)) == 0
    assert result.getpixel((0, 0)) == 255


@pytest.mark.parametrize("mode", images.DITHER_MODES)
def test_near_white_prints_as_clean_paper(mode):
    result = images.render_photo(Image.new("L", (64, 64), 252), images.PhotoOptions(autocontrast=False, dither=mode, width=64))

    assert _black_fraction(result) == 0


@pytest.mark.parametrize("mode", images.DITHER_MODES)
def test_white_backgrounds_stay_clean_after_autocontrast(mode):
    # With a darkest tone of 20, Pillow's autocontrast rounds pure white down to 254.
    photo = Image.new("L", (200, 200), 255)
    photo.paste(20, (60, 60, 140, 140))

    result = images.render_photo(photo, images.PhotoOptions(dither=mode, width=200))

    assert _black_fraction(result.crop((0, 0, 50, 50))) == 0


def test_render_photo_brightness_shifts_tone():
    gray = Image.new("L", (64, 64), 128)

    darker = images.render_photo(gray, images.PhotoOptions(brightness=-0.5, autocontrast=False, width=64))
    lighter = images.render_photo(gray, images.PhotoOptions(brightness=0.5, autocontrast=False, width=64))

    assert _black_fraction(darker) > _black_fraction(lighter)


@pytest.mark.parametrize(
    "field,value",
    [("rotate", 45), ("brightness", 2.0), ("contrast", -1.5), ("dither", "halftone"), ("width", 8), ("width", 385)],
)
def test_photo_options_validate_their_ranges(field, value):
    with pytest.raises(ValueError):
        images.PhotoOptions(**{field: value})


def test_sliver_shaped_pictures_are_refused_before_resizing():
    sliver = Image.new("L", (4, 400), 128)  # at 384 px wide this would be 38,400 px tall

    with pytest.raises(ValueError, match="too tall to print"):
        images.render_photo(sliver)


def test_pictures_exactly_at_the_height_limit_still_render():
    tall = Image.new("L", (12, 1000), 128)  # at 384 px wide: exactly 32,000 px

    assert images.render_photo(tall, images.PhotoOptions(dither="threshold")).size == (384, images.MAX_OUTPUT_HEIGHT)
