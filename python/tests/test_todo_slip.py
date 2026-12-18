import datetime as dt

from receipt_printer.core.markdown_parser import ListBlock, parse_document
from receipt_printer.core.renderer import render_design
from receipt_todo.slip import build_slip
from receipt_todo.tasks import parse_tasks

DAY = dt.date(2026, 12, 12)
TEXT = "## A\n- [ ] one\n- [x] done\n## Empty\n- [x] only done\n## C\n- [ ] two\n"


def slip(text=TEXT, **kw):
    return build_slip(parse_tasks(text), today=DAY, **kw)


def test_open_only_drops_done_and_empty_sections():
    md = slip()
    assert md.startswith("# TODO\n")
    assert "Sat 12 Dec 2026" in md
    assert "- [ ] one" in md and "- [ ] two" in md
    assert "done" not in md and "## Empty" not in md
    assert "2 open tasks" in md


def test_include_done():
    md = slip(include_done=True)
    assert "- [x] done" in md and "## Empty" in md and "- [x] only done" in md
    assert "2 open tasks" in md


def test_singular_footer_and_nothing_to_print():
    assert "1 open task\n" in slip("- [ ] x\n")
    assert slip("- [x] x\n") is None
    assert slip("") is None


def test_unnamed_section_has_no_heading():
    assert "##" not in slip("- [ ] x\n")


def test_directive_looking_text_is_harmless():
    nasty = [
        "!image(../../../etc/passwd)",
        "!qr(hello)",
        "!text(size=999): boom",
        "!divider(style=nope)",
        "**unclosed *star `tick ~~strike",
        "``` fence",
        "# not a heading",
    ]
    text = "## !image(x.png)\n" + "".join(f"- [ ] {t}\n" for t in nasty)
    _, elements = parse_document(slip(text))
    lists = [e for e in elements if isinstance(e, ListBlock)]
    assert len(lists) == 1 and len(lists[0].items) == len(nasty)
    assert [type(e).__name__ for e in elements].count("ImageBlock") == 0
    assert [type(e).__name__ for e in elements].count("MachineCode") == 0


def test_slip_renders_384_wide():
    settings, elements = parse_document(slip(include_done=True))
    image = render_design(settings, elements)
    assert image.width == 384 and image.height > 50
