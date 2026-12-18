---
quality: 5
energy: 24000
speed: 16
font_size: 24
font_family: mono
figlet_font: small
---

# PRINT KIT

!text(font=pixel,size=24,align=center): RECEIPTCTL STYLEGUIDE / V1

!text(font=sans,size=16,align=center): 384 DOTS / 58 MM / 203 DPI

---

## QUICK REFERENCE

This print is a visual catalog of the text, layout, ASCII, and machine-readable elements supported by receiptctl.

> Preview first. Print second. Scan everything.

!divider(style=stars)

## FONT FAMILIES

!text(font=sans,size=24): SANS / DejaVu Sans

!text(font=serif,size=24): SERIF / DejaVu Serif

!text(font=mono,size=24): MONO / DejaVu Sans Mono

!text(font=pixel,size=24): PIXEL / Tiny5

!text(font=sans,size=16): ABCDEFGHIJKLMNOPQRSTUVWXYZ

!text(font=serif,size=16): abcdefghijklmnopqrstuvwxyz

!text(font=mono,size=16): 0123456789 !@#$%&*+-=/?:;

!divider(style=dotted)

## FONT SIZES

!fonttest(12,16,20,24,28,32,40)

!divider(style=stars)

## FIGLET FONTS

!figlet(font=small): SMALL

!figlet(font=slant): SLANT

!figlet(font=digital): 12345

!divider(style=dotted)

## HEADING LEVELS

### LEVEL THREE

#### LEVEL FOUR

##### LEVEL FIVE

###### LEVEL SIX

!divider(style=stars)

## INLINE TREATMENTS

Plain text sits on the normal paper background.

This sentence mixes **bold**, *italic*, and ***bold italic*** text in one wrapped paragraph.

Use ++underline++ for emphasis and ~~strikethrough~~ for deleted or superseded information.

Inline `code and commands` stay visually distinct from prose.

Use ==inverse video== for labels that need the strongest contrast.

!text(font=sans,size=24,align=center,inverse=true): FULL WIDTH INVERSE

!divider(style=dotted)

## ALIGNMENT

!text(font=serif,size=22,align=left): LEFT ALIGNED

!text(font=serif,size=22,align=center): CENTER ALIGNED

!text(font=serif,size=22,align=right): RIGHT ALIGNED

This paragraph demonstrates automatic word wrapping across the printable width. Long lines are measured in pixels and wrapped without overflowing the 384-dot canvas.

SUPERCALIFRAGILISTICEXPIALIDOCIOUS-RECEIPT-PRINTER-WRAP-TEST

!divider(style=stars)

## LISTS

- Plain bullet item
- Item with **bold emphasis**
- A deliberately longer bullet item that wraps onto another line while preserving a clean hanging indent under the item text

1. First numbered step
2. Second numbered step
3. Third step with `inline code`

- [x] Fonts loaded
- [x] Layout rendered
- [ ] Physical scan verified
- [ ] Demo delivered

!divider(style=stars)

## DIVIDERS

SINGLE

!divider(style=single)

DOUBLE / MARKDOWN HORIZONTAL RULE

---

DASHED

!divider(style=dashed)

DOTTED

!divider(style=dotted)

STARS

!divider(style=stars)

## QUOTES + CODE

> Good tools explain themselves.
> Good demos prove the explanation.

```
$ receiptctl preview samples/styleguide.md
$ receiptctl print samples/styleguide.md

ASCII TABLE
+-----------+-------+
| MODE      | READY |
+-----------+-------+
| TEXT      | YES   |
| BARCODES  | YES   |
+-----------+-------+
```

!divider(style=dotted)

## ASCII GLYPHS

```
BOX:  +-----+  [ ] [x]
ARROW: <-  ^  ->  v
MATH:  + - * / = %
BITS:  0000 1010 1111
SHADE: . : * # @
```

!art(styleguide-art.txt)

!divider(style=stars)

## PICTURES

!image(styleguide-photo.gif, width=192)

!text(font=sans,size=16,align=center): !image(file, width=192) / atkinson

!image(styleguide-photo.gif, width=128, dither=ordered)

!text(font=sans,size=16,align=center): width=128, dither=ordered

!divider(style=stars)

## ICONS

!icon(day-sunny, size=32, text=20): **Sun**   53/31  Clear

!icon(snow, size=32, text=20, font=sans): **Tue**   28/12  Snow

!icon(moon-alt-full, size=32, text=20): **Moon**  full, 100% lit
!text(font=sans,size=16,align=center): !icon(name, size=N, text=N, font=F): text

!divider(style=stars)

## QR CODE

Project repository:

`https://github.com/areimel/receipt-printer`

!qr(https://github.com/areimel/receipt-printer)

!divider(style=dotted)

## CODE 128 / 1D

Payload: `STYLE128-26`

!barcode(code128, STYLE128-26)

!divider(style=dotted)

## DATA MATRIX / 2D

Payload: `receiptctl|datamatrix|v1`

!barcode(datamatrix, receiptctl|datamatrix|v1)

!divider(style=dotted)

## PDF417 / 2D

Payload contains project, document, and version metadata.

!barcode(pdf417, {"project":"receiptctl","document":"styleguide","version":1})

!divider(style=stars)

## PRINT SETTINGS

```
quality:     5
energy:  24000
speed:      16
width: 384 px
density: 203 DPI
```

!text(font=pixel,size=24,align=center): END OF LINE

!text(font=sans,size=16,align=center): CUT HERE - - - - - - - - -
