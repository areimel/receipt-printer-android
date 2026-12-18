import pytest
from PIL import ImageOps

from receipt_printer.core.markdown_parser import MachineCode, parse_body
from receipt_printer.core.renderer import MAX_CODE_WIDTH, _render_element, render_design


DEMO_CODES = [
    MachineCode("qr", "https://github.com/areimel/receipt-printer"),
    MachineCode("code128", "STYLE128-26"),
    MachineCode("datamatrix", "receiptctl|datamatrix|v1"),
    MachineCode("pdf417", '{"project":"receiptctl","document":"styleguide","version":1}'),
]


def _ink_bbox(image):
    return ImageOps.invert(image.convert("L")).getbbox()


def test_machine_code_directives_parse_payloads():
    elements = parse_body(
        "!qr(https://example.com/a_(b))\n\n"
        "!barcode(code128, DEMO-128)\n\n"
        "!barcode(datamatrix, hello|world)\n\n"
        "!barcode(pdf417, {\"demo\":1})"
    )

    assert [(element.kind, element.payload) for element in elements] == [
        ("qr", "https://example.com/a_(b)"),
        ("code128", "DEMO-128"),
        ("datamatrix", "hello|world"),
        ("pdf417", '{"demo":1}'),
    ]


@pytest.mark.parametrize("element", DEMO_CODES, ids=lambda element: element.kind)
def test_machine_codes_render_centered_with_quiet_space(element):
    image = _render_element(element, {})
    bbox = _ink_bbox(image)

    assert image.mode == "1"
    assert image.width == 384
    assert bbox is not None
    assert bbox[0] >= (384 - MAX_CODE_WIDTH) // 2
    assert bbox[2] <= 384 - (384 - MAX_CODE_WIDTH) // 2
    assert bbox[1] >= 8
    assert bbox[3] <= image.height - 8
    assert abs(((bbox[0] + bbox[2]) / 2) - 192) < 3


def test_machine_code_errors_are_clear():
    with pytest.raises(ValueError, match="unknown barcode kind"):
        parse_body("!barcode(upca, 123)")
    with pytest.raises(ValueError, match="payload must not be empty"):
        parse_body("!qr()")
    with pytest.raises(ValueError, match="ASCII"):
        parse_body("!barcode(code128, café)")
    with pytest.raises(ValueError, match="minimum scannable"):
        _render_element(MachineCode("code128", "X" * 100), {})


def test_all_machine_codes_render_in_one_design():
    image = render_design({}, DEMO_CODES)

    assert image.mode == "1"
    assert image.width == 384
    assert _ink_bbox(image) is not None
