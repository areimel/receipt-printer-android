"""Designs that arrive over the web must not be able to read files on the server."""

from pathlib import Path

import pytest

from receipt_printer.core.markdown_parser import AsciiArt, DesignError, FigletBanner, parse_document, _resolve_asset_path


def test_frontmatter_figlet_font_must_be_an_installed_font():
    with pytest.raises(DesignError) as caught:
        parse_document("---\nquality: 5\nfiglet_font: ../../../etc/passwd\n---\n\n# HI\n")

    assert caught.value.line == 3
    assert "unknown FIGlet font" in caught.value.message


def test_figlet_directive_font_must_be_an_installed_font():
    with pytest.raises(DesignError) as caught:
        parse_document("Intro\n\n!figlet(font=/tmp/evil): HI\n")

    assert caught.value.line == 3
    assert "unknown FIGlet font '/tmp/evil'" in caught.value.message


def test_installed_figlet_fonts_still_parse():
    settings, elements = parse_document("---\nfiglet_font: small\n---\n\n!figlet(font=banner3-D): OK\n")

    assert settings["figlet_font"] == "small"
    assert elements == [FigletBanner("OK", "banner3-D")]


SAMPLES = Path(__file__).resolve().parents[2] / "samples"


@pytest.fixture
def roots(tmp_path):
    library, samples = tmp_path / "library", tmp_path / "samples"
    library.mkdir()
    samples.mkdir()
    (library / "mine.txt").write_text("mine", encoding="utf-8")
    (samples / "skull.txt").write_text("skull", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    return library, samples


def _art_paths(text, base_dir, roots):
    _, elements = parse_document(text, base_dir=base_dir, asset_roots=roots)
    return [Path(element.filepath) for element in elements if isinstance(element, AsciiArt)]


def test_web_art_resolves_in_the_designs_own_folder_first(roots):
    library, _ = roots
    assert _art_paths("!art(mine.txt)", library, roots) == [(library / "mine.txt").resolve()]


def test_web_art_falls_back_to_the_other_root(roots):
    library, samples = roots
    assert _art_paths("!art(skull.txt)", library, roots) == [(samples / "skull.txt").resolve()]


def test_missing_web_art_stays_a_placeholder_inside_the_designs_folder(roots):
    library, _ = roots
    assert _art_paths("!art(nope.txt)", library, roots) == [(library / "nope.txt").resolve()]


@pytest.mark.parametrize(
    "raw",
    [
        "/etc/passwd", "../secret.txt", "sub/../../secret.txt", "..\\secret.txt",
        "C:\\Windows\\win.ini", "C:/Windows/win.ini", "\\\\server\\share\\x.txt",
    ],
)
def test_web_art_cannot_leave_the_library(roots, raw):
    library, _ = roots

    with pytest.raises(DesignError) as caught:
        parse_document(f"Intro\n\n!art({raw})", base_dir=library, asset_roots=roots)

    assert caught.value.line == 3
    assert "stay inside the library" in caught.value.message


def test_symlinks_out_of_the_library_are_rejected(roots, tmp_path):
    library, _ = roots
    (library / "link.txt").symlink_to(tmp_path / "secret.txt")

    with pytest.raises(DesignError, match="stay inside the library"):
        parse_document("!art(link.txt)", base_dir=library, asset_roots=roots)


@pytest.mark.parametrize("design", sorted(SAMPLES.glob("*.md")), ids=lambda path: path.name)
def test_every_sample_finds_its_art_in_web_mode(design):
    _, elements = parse_document(design.read_text(encoding="utf-8"), base_dir=SAMPLES, asset_roots=[SAMPLES])

    assert all(Path(element.filepath).is_file() for element in elements if isinstance(element, AsciiArt))


def test_design_folder_outside_the_roots_falls_back_to_the_roots(tmp_path):
    library = tmp_path / "library"
    library.mkdir()
    (library / "skull.txt").write_text("skull\n", encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    resolved = _resolve_asset_path("skull.txt", elsewhere, [library])

    assert resolved == str((library / "skull.txt").resolve())
