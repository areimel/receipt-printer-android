"""Parse receipt Markdown and custom directives into typed layout elements."""

from __future__ import annotations

import functools
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath

import pyfiglet
import yaml

from receipt_printer.core import fonts, icons, images
from receipt_printer.core.protocol import DEFAULT_ENERGY, DEFAULT_QUALITY, DEFAULT_SPEED

DEFAULT_SETTINGS = {
    "quality": DEFAULT_QUALITY, "energy": DEFAULT_ENERGY, "speed": DEFAULT_SPEED,
    "font_size": 24, "font_family": "mono", "figlet_font": "ansi_shadow",
}
DIVIDER_STYLES = ("single", "double", "dashed", "dotted", "stars")
ALIGNMENTS = ("left", "center", "right")
MACHINE_CODE_KINDS = ("qr", "code128", "datamatrix", "pdf417")
PRINT_SETTING_RANGES = {"quality": (1, 5), "speed": (8, 32), "energy": (0, 0xFFFF)}

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?\n)?---\s*\n?", re.DOTALL)
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_HR_RE = re.compile(r"^\s{0,3}-{3,}\s*$")
_BLOCKQUOTE_RE = re.compile(r"^\s{0,3}>\s?(.*)$")
_ART_RE = re.compile(r"^\s*!art\(([^)]*)\)\s*$")
_FONTTEST_RE = re.compile(r"^\s*!fonttest\(([^)]*)\)\s*$")
_TEXT_RE = re.compile(r"^\s*!text\(([^)]*)\):\s*(.*)$")
_FIGLET_RE = re.compile(r"^\s*!figlet\(([^)]*)\):\s*(.*)$")
_DIVIDER_RE = re.compile(r"^\s*!divider\(([^)]*)\)\s*$")
_QR_RE = re.compile(r"^\s*!qr\((.*)\)\s*$")
_BARCODE_RE = re.compile(r"^\s*!barcode\(\s*([^,]+),\s*(.*)\)\s*$")
_TASK_RE = re.compile(r"^\s{0,3}[-*+]\s+\[([ xX])\]\s+(.*)$")
_ORDERED_RE = re.compile(r"^\s{0,3}(\d+)\.\s+(.*)$")
_BULLET_RE = re.compile(r"^\s{0,3}[-*+]\s+(.*)$")
_FENCE_RE = re.compile(r"^\s{0,3}```")
_ICON_RE = re.compile(r"^\s*!icon\(([^)]*)\)\s*(?::[ ]?(.*))?$")
_IMAGE_RE = re.compile(r"^\s*!image\(\s*([^,)]+?)\s*(?:,([^)]*))?\)\s*$")

_ASSET_PATH_ERROR = "asset paths must be relative, use forward slashes, and stay inside the library"


class DesignError(ValueError):
    """A problem in a design, tied to the 1-based line of the source file when known.

    It is a ValueError, so existing ``except ValueError`` handling keeps working,
    and ``str()`` keeps the "line N: message" format the CLI has always shown.
    """

    def __init__(self, message: str, line: int | None = None) -> None:
        self.message = message
        self.line = line
        super().__init__(f"line {line}: {message}" if line is not None else message)


@dataclass(frozen=True)
class TextRun:
    text: str
    styles: frozenset[str] = frozenset()


@dataclass
class FigletBanner:
    text: str
    font: str | None = None
    line: int | None = field(default=None, compare=False)


@dataclass
class Heading:
    text: str
    level: int
    line: int | None = field(default=None, compare=False)


@dataclass
class Paragraph:
    text: str = ""
    runs: list[TextRun] = field(default_factory=list)
    font_family: str | None = None
    font_size: int | None = None
    align: str = "left"
    inverse: bool = False
    line: int | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        if not self.runs and self.text:
            self.runs = [TextRun(self.text)]
        elif self.runs and not self.text:
            self.text = "".join(run.text for run in self.runs)


@dataclass
class Divider:
    style: str = "double"
    line: int | None = field(default=None, compare=False)


@dataclass
class CodeBlock:
    text: str
    line: int | None = field(default=None, compare=False)


@dataclass
class BlockQuote:
    text: str
    line: int | None = field(default=None, compare=False)


@dataclass
class AsciiArt:
    filepath: str
    line: int | None = field(default=None, compare=False)


@dataclass
class FontSizeTest:
    sizes: list[int]
    line: int | None = field(default=None, compare=False)


@dataclass
class ListItem:
    text: str
    runs: list[TextRun] = field(default_factory=list)
    checked: bool | None = None


@dataclass
class ListBlock:
    items: list[ListItem]
    ordered: bool = False
    task: bool = False
    line: int | None = field(default=None, compare=False)


@dataclass
class MachineCode:
    kind: str
    payload: str
    line: int | None = field(default=None, compare=False)


@dataclass
class ImageBlock:
    filepath: str
    width: int | None = None
    dither: str | None = None
    line: int | None = field(default=None, compare=False)


@dataclass
class IconRow:
    name: str
    size: int = icons.DEFAULT_ICON_SIZE
    text_size: int | None = None
    font_family: str | None = None
    runs: list[TextRun] = field(default_factory=list)
    line: int | None = field(default=None, compare=False)


Element = (
    FigletBanner | Heading | Paragraph | Divider | CodeBlock | BlockQuote | AsciiArt | FontSizeTest
    | ListBlock | MachineCode | ImageBlock | IconRow
)


def _coalesce_runs(runs: list[TextRun]) -> list[TextRun]:
    merged: list[TextRun] = []
    for run in runs:
        if not run.text:
            continue
        if merged and merged[-1].styles == run.styles:
            merged[-1] = TextRun(merged[-1].text + run.text, run.styles)
        else:
            merged.append(run)
    return merged


def parse_inline(text: str) -> list[TextRun]:
    """Parse the deliberately small receipt-safe inline markup set."""
    markers = (
        ("***", frozenset({"bold", "italic"})), ("**", frozenset({"bold"})),
        ("++", frozenset({"underline"})), ("~~", frozenset({"strikethrough"})),
        ("==", frozenset({"inverse"})), ("`", frozenset({"code"})),
        ("*", frozenset({"italic"})),
    )
    runs: list[TextRun] = []
    plain: list[str] = []
    i = 0
    while i < len(text):
        match = next(((marker, styles) for marker, styles in markers if text.startswith(marker, i)), None)
        if match is None:
            plain.append(text[i])
            i += 1
            continue
        marker, styles = match
        end = text.find(marker, i + len(marker))
        if end < 0 or end == i + len(marker):
            plain.append(marker)
            i += len(marker)
            continue
        if plain:
            runs.append(TextRun("".join(plain)))
            plain.clear()
        runs.append(TextRun(text[i + len(marker):end], styles))
        i = end + len(marker)
    if plain:
        runs.append(TextRun("".join(plain)))
    return _coalesce_runs(runs)


def _parse_options(raw: str, *, allowed: set[str]) -> dict[str, str]:
    options: dict[str, str] = {}
    if not raw.strip():
        return options
    for part in raw.split(","):
        key, separator, value = part.strip().partition("=")
        if not separator or not key or not value:
            raise ValueError(f"invalid directive option {part.strip()!r}; expected key=value")
        if key not in allowed:
            raise ValueError(f"unknown directive option {key!r}")
        options[key] = value
    return options


def _validate_font_size(value: object) -> int:
    try:
        size = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"font size must be an integer, got {value!r}") from exc
    if not fonts.MIN_FONT_SIZE <= size <= fonts.MAX_FONT_SIZE:
        raise ValueError(f"font size must be between {fonts.MIN_FONT_SIZE} and {fonts.MAX_FONT_SIZE}, got {size}")
    return size


def _validate_icon_size(value: object) -> int:
    try:
        size = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"icon size must be an integer, got {value!r}") from exc
    if not icons.MIN_ICON_SIZE <= size <= icons.MAX_ICON_SIZE:
        raise ValueError(f"icon size must be between {icons.MIN_ICON_SIZE} and {icons.MAX_ICON_SIZE}, got {size}")
    return size


def _validate_image_width(value: object) -> int:
    try:
        width = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"width must be a whole number of pixels, got {value!r}") from exc
    if not images.MIN_WIDTH <= width <= images.PRINT_WIDTH:
        raise ValueError(f"width must be between {images.MIN_WIDTH} and {images.PRINT_WIDTH} pixels, got {width}")
    return width


def parse_design(filepath: str) -> tuple[dict, list[Element]]:
    design_path = Path(filepath).resolve()
    content = design_path.read_text(encoding="utf-8")
    return parse_document(content, base_dir=design_path.parent)


def parse_document(
    content: str,
    *,
    base_dir: Path | None = None,
    asset_roots: Sequence[Path] | None = None,
) -> tuple[dict, list[Element]]:
    """Parse a whole design. Error and element line numbers count from the top of ``content``.

    Pass ``asset_roots`` for designs that arrive over the web, so ``!art`` and
    ``!image`` can only read files inside those folders.
    """
    settings, body, line_offset = _split_frontmatter(content.removeprefix("\ufeff"))
    return settings, parse_body(body, base_dir=base_dir, line_offset=line_offset, asset_roots=asset_roots)


def parse_frontmatter(content: str) -> tuple[dict, str]:
    settings, body, _ = _split_frontmatter(content)
    return settings, body


def _split_frontmatter(content: str) -> tuple[dict, str, int]:
    """Return the settings, the body, and how many file lines come before the body."""
    match = _FRONTMATTER_RE.match(content)
    if not match:
        return dict(DEFAULT_SETTINGS), content, 0
    frontmatter = match.group(1) or ""
    first_line = content.count("\n", 0, match.start(1)) + 1 if match.group(1) is not None else 2
    try:
        parsed = yaml.safe_load(frontmatter) or {}
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        problem = getattr(exc, "problem", None) or str(exc)
        line = first_line + mark.line if mark is not None else first_line
        raise DesignError(f"invalid YAML frontmatter: {problem}", line) from exc
    if not isinstance(parsed, dict):
        raise DesignError("frontmatter must be a YAML mapping", first_line)
    settings = dict(DEFAULT_SETTINGS)
    settings.update(parsed)
    _validate_settings(settings, _key_lines(frontmatter, first_line))
    # The regex also swallows blank lines after the closing ---, so count newlines, not frontmatter lines.
    return settings, content[match.end():], content.count("\n", 0, match.end())


def _key_lines(frontmatter: str, first_line: int) -> dict[str, int]:
    """Map each top-level ``key:`` in the frontmatter to its file line."""
    lines: dict[str, int] = {}
    for number, text in enumerate(frontmatter.split("\n"), first_line):
        key = re.match(r"([A-Za-z_][\w-]*)\s*:", text)
        if key:
            lines.setdefault(key.group(1), number)
    return lines


def _validate_settings(settings: dict, key_lines: dict[str, int]) -> None:
    """Normalize settings in place; a bad value becomes a DesignError on its key's line."""
    validators = {
        "font_size": _validate_font_size,
        "font_family": _validate_font_family,
        "figlet_font": _validate_figlet_font,
        **{key: functools.partial(_validate_print_setting, key) for key in PRINT_SETTING_RANGES},
    }
    for key, validate in validators.items():
        try:
            settings[key] = validate(settings[key])
        except ValueError as exc:
            raise DesignError(str(exc), key_lines.get(key)) from exc


def _validate_print_setting(key: str, value: object) -> int:
    """Quality, speed and energy must be whole numbers in the protocol's ranges."""
    low, high = PRINT_SETTING_RANGES[key]
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError(f"{key} must be a whole number from {low} to {high}, got {value!r}")
    try:
        number = int(value)
    except ValueError:
        raise ValueError(f"{key} must be a whole number from {low} to {high}, got {value!r}") from None
    if not low <= number <= high:
        raise ValueError(f"{key} must be a whole number from {low} to {high}, got {number}")
    return number


@functools.lru_cache(maxsize=1)
def _installed_figlet_fonts() -> frozenset[str]:
    return frozenset(pyfiglet.FigletFont.getFonts())


def _validate_font_family(value: object) -> str:
    family = str(value).lower()
    if family not in fonts.FONT_FAMILIES:
        raise ValueError(f"unknown font family {family!r}; choose from: {', '.join(fonts.FONT_FAMILIES)}")
    return family


def _validate_figlet_font(value: object) -> str:
    """Only fonts pyfiglet ships: any other name lets pyfiglet open arbitrary files."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("figlet_font must be a nonempty string")
    if value not in _installed_figlet_fonts():
        raise ValueError(f"unknown FIGlet font {value!r}")
    return value


def _paragraph(text: str, **options: object) -> Paragraph:
    runs = parse_inline(text)
    return Paragraph(text="".join(run.text for run in runs), runs=runs, **options)


def _resolve_art_path(raw_path: str, base_dir: Path | None) -> str:
    path = Path(raw_path)
    if path.is_absolute() or base_dir is None:
        return str(path)
    document_relative = base_dir / path
    if document_relative.exists():
        return str(document_relative)
    if path.exists():
        return str(path.resolve())
    return str(document_relative)


def _resolve_asset_path(raw_path: str, base_dir: Path | None, asset_roots: Sequence[Path] | None) -> str:
    """Resolve an ``!art``/``!image`` path.

    Files on disk (``asset_roots`` is None, the CLI) keep the old rule: the
    design's folder first, then the working directory. Designs from the web
    pass ``asset_roots``: the path must be relative and land inside one of
    the roots even after following symlinks. The design's own folder is
    tried first when it lies inside a root, then the roots. A missing file is not an error here;
    the renderer prints a placeholder for it.
    """
    if asset_roots is None:
        return _resolve_art_path(raw_path, base_dir)
    if "\\" in raw_path or PureWindowsPath(raw_path).drive or Path(raw_path).is_absolute():
        raise ValueError(_ASSET_PATH_ERROR)
    roots = [Path(root).resolve() for root in asset_roots]
    if not roots:
        raise ValueError(_ASSET_PATH_ERROR)
    design_folder = Path(base_dir).resolve() if base_dir is not None else None
    in_sandbox = design_folder is not None and any(design_folder.is_relative_to(root) for root in roots)
    search = ([design_folder] if in_sandbox else []) + roots
    candidates = []
    for folder in dict.fromkeys(search):
        candidate = (folder / raw_path).resolve()
        if not any(candidate.is_relative_to(root) for root in roots):
            raise ValueError(_ASSET_PATH_ERROR)
        candidates.append(candidate)
    return str(next((candidate for candidate in candidates if candidate.is_file()), candidates[0]))


def parse_body(
    body: str,
    base_dir: Path | None = None,
    *,
    line_offset: int = 0,
    asset_roots: Sequence[Path] | None = None,
) -> list[Element]:
    """Parse the Markdown body into elements.

    ``line_offset`` is how many file lines come before ``body`` (the
    frontmatter), so errors and ``element.line`` use file line numbers.
    """
    lines = body.split("\n")
    elements: list[Element] = []
    paragraph_buf: list[str] = []
    quote_buf: list[str] = []
    list_items: list[ListItem] = []
    list_kind: tuple[bool, bool] | None = None
    paragraph_line = quote_line = list_line = 0
    i = 0

    def file_line() -> int:
        return i + 1 + line_offset

    def error(message: str) -> DesignError:
        return DesignError(message, file_line())

    def emit(element: Element, line: int | None = None) -> None:
        element.line = file_line() if line is None else line
        elements.append(element)

    def flush_paragraph() -> None:
        if paragraph_buf:
            text = " ".join(paragraph_buf).strip()
            if text:
                emit(_paragraph(text), paragraph_line)
            paragraph_buf.clear()

    def flush_quote() -> None:
        if quote_buf:
            emit(BlockQuote(text="\n".join(quote_buf).strip()), quote_line)
            quote_buf.clear()

    def flush_list() -> None:
        nonlocal list_kind
        if list_items and list_kind is not None:
            emit(ListBlock(list(list_items), ordered=list_kind[0], task=list_kind[1]), list_line)
        list_items.clear()
        list_kind = None

    def flush_all() -> None:
        flush_paragraph(); flush_quote(); flush_list()

    def add_list_item(text: str, kind: tuple[bool, bool], checked: bool | None = None) -> None:
        nonlocal list_kind, list_line
        flush_paragraph(); flush_quote()
        if list_kind is not None and list_kind != kind:
            flush_list()
        if not list_items:
            list_line = file_line()
        list_kind = kind
        runs = parse_inline(text)
        list_items.append(ListItem("".join(run.text for run in runs), runs, checked))

    while i < len(lines):
        line = lines[i]
        if _FENCE_RE.match(line):
            flush_all(); fence_line = file_line(); code_lines: list[str] = []; i += 1
            while i < len(lines) and not _FENCE_RE.match(lines[i]):
                code_lines.append(lines[i]); i += 1
            if i < len(lines): i += 1
            emit(CodeBlock("\n".join(code_lines)), fence_line); continue
        if not line.strip():
            flush_all(); i += 1; continue

        task = _TASK_RE.match(line)
        if task:
            add_list_item(task.group(2), (False, True), task.group(1).lower() == "x"); i += 1; continue
        ordered = _ORDERED_RE.match(line)
        if ordered:
            add_list_item(ordered.group(2), (True, False)); i += 1; continue
        bullet = _BULLET_RE.match(line)
        if bullet:
            add_list_item(bullet.group(1), (False, False)); i += 1; continue

        flush_list()
        if _HR_RE.match(line):
            flush_paragraph(); flush_quote(); emit(Divider()); i += 1; continue
        divider = _DIVIDER_RE.match(line)
        if divider:
            flush_paragraph(); flush_quote()
            try:
                style = _parse_options(divider.group(1), allowed={"style"}).get("style", "double")
                if style not in DIVIDER_STYLES:
                    raise ValueError(f"unknown divider style {style!r}; choose from: {', '.join(DIVIDER_STYLES)}")
            except ValueError as exc:
                raise error(str(exc)) from exc
            emit(Divider(style)); i += 1; continue
        text_directive = _TEXT_RE.match(line)
        if text_directive:
            flush_paragraph(); flush_quote()
            try:
                opts = _parse_options(text_directive.group(1), allowed={"font", "size", "align", "inverse"})
                family = opts.get("font")
                if family is not None and family not in fonts.FONT_FAMILIES:
                    raise ValueError(f"unknown font family {family!r}; choose from: {', '.join(fonts.FONT_FAMILIES)}")
                size = _validate_font_size(opts["size"]) if "size" in opts else None
                align = opts.get("align", "left")
                if align not in ALIGNMENTS:
                    raise ValueError(f"unknown alignment {align!r}; choose from: {', '.join(ALIGNMENTS)}")
                inverse = opts.get("inverse", "false").lower()
                if inverse not in {"true", "false"}:
                    raise ValueError("inverse must be true or false")
            except ValueError as exc:
                raise error(str(exc)) from exc
            emit(_paragraph(text_directive.group(2), font_family=family, font_size=size, align=align, inverse=inverse == "true"))
            i += 1; continue
        figlet = _FIGLET_RE.match(line)
        if figlet:
            flush_paragraph(); flush_quote()
            try:
                opts = _parse_options(figlet.group(1), allowed={"font"}); text = figlet.group(2).strip()
                if not text: raise ValueError("figlet text must not be empty")
                font = _validate_figlet_font(opts["font"]) if "font" in opts else None
            except ValueError as exc:
                raise error(str(exc)) from exc
            emit(FigletBanner(text, font)); i += 1; continue
        art = _ART_RE.match(line)
        if art:
            flush_paragraph(); flush_quote()
            try:
                path = _resolve_asset_path(art.group(1).strip(), base_dir, asset_roots)
            except ValueError as exc:
                raise error(str(exc)) from exc
            emit(AsciiArt(path)); i += 1; continue
        icon = _ICON_RE.match(line)
        if icon:
            flush_paragraph(); flush_quote()
            try:
                name, _, rest = icon.group(1).partition(",")
                name = name.strip()
                if not name:
                    raise ValueError("icon name must not be empty")
                if name not in icons.icon_names():
                    raise ValueError(f"unknown icon {name!r}; browse the names at https://icon-sets.iconify.design/wi/")
                opts = _parse_options(rest, allowed={"size", "text", "font"})
                family = opts.get("font")
                if family is not None and family not in fonts.FONT_FAMILIES:
                    raise ValueError(f"unknown font family {family!r}; choose from: {', '.join(fonts.FONT_FAMILIES)}")
                size = _validate_icon_size(opts["size"]) if "size" in opts else icons.DEFAULT_ICON_SIZE
                text_size = _validate_font_size(opts["text"]) if "text" in opts else None
            except ValueError as exc:
                raise error(str(exc)) from exc
            # parse_inline keeps every space, which is how columns line up between rows.
            emit(IconRow(name, size, text_size, family, parse_inline((icon.group(2) or "").rstrip())))
            i += 1; continue
        image = _IMAGE_RE.match(line)
        if image:
            flush_paragraph(); flush_quote()
            try:
                opts = _parse_options(image.group(2) or "", allowed={"width", "dither"})
                width = _validate_image_width(opts["width"]) if "width" in opts else None
                dither = opts.get("dither")
                if dither is not None and dither not in images.DITHER_MODES:
                    raise ValueError(f"unknown dither style {dither!r}; choose from: {', '.join(images.DITHER_MODES)}")
                path = _resolve_asset_path(image.group(1).strip(), base_dir, asset_roots)
            except ValueError as exc:
                raise error(str(exc)) from exc
            emit(ImageBlock(path, width, dither)); i += 1; continue
        fonttest = _FONTTEST_RE.match(line)
        if fonttest:
            flush_paragraph(); flush_quote()
            try:
                sizes = [_validate_font_size(value.strip()) for value in fonttest.group(1).split(",") if value.strip()]
                if not sizes: raise ValueError("fonttest requires at least one size")
            except ValueError as exc:
                raise error(str(exc)) from exc
            emit(FontSizeTest(sizes)); i += 1; continue
        qr = _QR_RE.match(line)
        if qr:
            flush_paragraph(); flush_quote(); payload = qr.group(1).strip()
            if not payload:
                raise error("QR payload must not be empty")
            emit(MachineCode("qr", payload)); i += 1; continue
        barcode = _BARCODE_RE.match(line)
        if barcode:
            flush_paragraph(); flush_quote()
            kind, payload = barcode.group(1).strip().lower(), barcode.group(2).strip()
            if kind not in MACHINE_CODE_KINDS[1:]:
                raise error(f"unknown barcode kind {kind!r}; choose from: {', '.join(MACHINE_CODE_KINDS[1:])}")
            if not payload:
                raise error("barcode payload must not be empty")
            if kind == "code128":
                try:
                    payload.encode("ascii")
                except UnicodeEncodeError as exc:
                    raise error("Code 128 payload must contain ASCII characters only") from exc
            emit(MachineCode(kind, payload)); i += 1; continue
        heading = _HEADING_RE.match(line)
        if heading:
            flush_paragraph(); flush_quote(); level = len(heading.group(1))
            emit(FigletBanner(heading.group(2)) if level == 1 else Heading(heading.group(2), level))
            i += 1; continue
        quote = _BLOCKQUOTE_RE.match(line)
        if quote:
            flush_paragraph()
            if not quote_buf: quote_line = file_line()
            quote_buf.append(quote.group(1)); i += 1; continue
        flush_quote()
        if not paragraph_buf: paragraph_line = file_line()
        paragraph_buf.append(line.strip()); i += 1

    flush_all()
    return elements
