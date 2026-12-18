# Receipt Printer for Android

MVP Android app (Kotlin, Jetpack Compose) that prints weather, to-do lists and pictures on an X6h mini Bluetooth thermal printer. The print engine is Python 3.12 run through Chaquopy; it is the same engine as the author's desktop project.

Read `PRD.md` first (scope, rules, roadmap). Design: `docs/superpowers/specs/2026-12-18-android-app-design.md`. Real printing is not yet verified on hardware. Do not claim it works.

## Stack

- Kotlin, Jetpack Compose, Material 3. minSdk 26, targetSdk 36, compileSdk 37.2. ABIs `arm64-v8a` and `x86_64` only.
- Chaquopy 17.2 runs Python 3.12 inside the app. Pip packages: pillow, pyyaml, pyfiglet, pystrich, httpx (plus their dependencies).
- DataStore for settings; app-private files for to-do lists. No Google Play Services.
- Versions live in `gradle/libs.versions.toml` and `app/build.gradle.kts`.
- Python tests: uv and pytest (`pyproject.toml`).

## Architecture

Kotlin, under `app/src/main/java/com/areimel/receiptprinter/`:

- `engine/ReceiptEngine.kt`: the engine interface and `RenderedPrint`. `ChaquopyReceiptEngine.kt` is the only Kotlin that touches Python. `PacketFraming.kt` splits the length-prefixed packet list from the bridge.
- `printer/Printer.kt`: `PrinterLink`, `PrinterScanner`, `PrinterDevice`, `PrintState`, `PrinterException`.
- `printer/PrintController.kt`: runs one print job at a time and exposes its state.
- `printer/DemoLink.kt`: the simulated printer.
- `printer/ble/`: `GattPort` and the Bluetooth link (chunking, pacing, buffer-full pause).
- `ui/`: theme, app shell, printer sheet, and the shared `PrintPane`.
- `weather/`, `todo/`, `photo/`, `settings/`: one folder per feature (screen and view model).
- `AppContainer.kt`, `ReceiptApp.kt`, `MainActivity.kt`: app wiring and entry points.
- Tests: `app/src/test/` (JVM), `app/src/androidTest/` (on device).

Python, under `python/` (added to Chaquopy as a source dir; `tests/` is excluded from the APK):

- `receipt_printer/core/`: `protocol.py`, `markdown_parser.py`, `renderer.py`, `images.py`, `fonts.py`, `icons.py`. Kept the same as desktop.
- `receipt_printer/assets/`: bundled fonts and icon font, with their licences.
- `receipt_weather/`: `forecast.py` (Open-Meteo), `geocode.py`, `slip.py`, `jacket.py`, `moon.py`.
- `receipt_todo/`: `tasks.py`, `slip.py`.
- `receipt_bridge.py`: the only Python module the app calls. Functions: `render_markdown`, `render_photo`, `weather_markdown`, `todo_markdown`, `find_place`, `protocol_constants`, `dither_modes`.
- `tests/`: pytest for the engine, weather, to-do and bridge.

Other: `samples/` (sample designs), `scripts/make_debug_assets.py` (makes the debug GIFs), `.research_docs/` (hardware and protocol notes), `docs/` (setup guide, design spec).

## Codebase rules

1. One print path: feature → Markdown or photo → `ReceiptEngine` → `RenderedPrint` (preview PNG and packets) → `PrintController` → `PrinterLink`. No feature talks to Bluetooth itself.
2. Every feature uses the shared `PrintPane` (preview, Print, progress, Cancel).
3. Protocol knowledge lives only in Python (`core/protocol.py`, exposed through `protocol_constants()`). Kotlin only compares bytes it is given.
4. New features add a bridge function in `receipt_bridge.py`. Kotlin never imports other Python modules.
5. `ChaquopyReceiptEngine.kt` is the only Kotlin that calls Python.
6. `core/` must match the desktop engine. A change that makes prints differ from desktop needs a written reason.
7. Ask for each permission when the feature needs it, not at launch.
8. Use platform `LocationManager` and `Geocoder` only. No Play-only APIs.
9. Local first: lists, settings and photos stay on the device. The only network calls are weather and the one-time city lookup.

## Commands

Run from the repo root.

```bash
uv sync                                  # Python env for the engine tests (.venv)
uv run pytest                            # Python engine, weather, to-do and bridge tests
./gradlew testDebugUnitTest              # Kotlin unit tests
./gradlew assembleDebug                  # Debug APK: app/build/outputs/apk/debug/app-debug.apk
./gradlew connectedDebugAndroidTest      # On-device engine test (needs emulator or phone)
adb install -r app/build/outputs/apk/debug/app-debug.apk
./gradlew --stop                         # Stop the Gradle daemon to free memory
```

Setup for a new machine: `docs/android-setup.md`.

## Build gotchas

- Python must be 3.12. `.python-version` says so. The build machine needs `python3.12` on PATH because Chaquopy installs the packages with it.
- Python packages are listed one by one in `app/build.gradle.kts`, installed with pip `--no-deps`. Reason: pyStrich 0.21 wants Pillow 12.3+, but the newest Android Pillow wheel is 11.0.0, which works. Adding a Python dependency means adding it AND its dependencies, with pinned versions, to that list.
- Desktop tests run a newer Pillow than the app ships. Rendering can differ slightly, so check rendering changes on the device.
- AGP and Chaquopy are coupled. Chaquopy 17.2 supports AGP 7.3 to 9.5 (see the note in `libs.versions.toml`). Raise them together, on purpose, and check Chaquopy's compatibility table first.
- Low memory: on a machine with about 16 GB RAM or less, running Gradle and the emulator together can freeze the computer. Build first, run `./gradlew --stop`, then start the emulator with `-memory 1536 -cores 2`.
- `local.properties` (SDK path) and keystores are machine-specific. Never commit them.
- The emulator cannot reach a real Bluetooth printer. Use the Demo printer there.

## Printer hardware

- **Model:** X6h mini Bluetooth thermal printer, a low-cost "cat printer". 58 mm paper, 384 dots across (48 mm printable), 203 DPI.
- **Protocol:** proprietary "51 78" binary. NOT ESC/POS. Standard thermal printer libraries will not work.
- **Packet:** header `51 78`, command, length, payload, CRC8 of the payload (poly 0x07), trailer `FF`.
- **Raster rows:** command `0xA2`, 48 bytes per 384-dot row.
- **Fonts:** none built in. All text is rasterized to a bitmap on the host.
- **BLE:** scan for names starting `X6h`. Service `ae30`, write `ae01` (without response), notify `ae02`.
- **Flow control:** the printer sends unsolicited buffer-full and buffer-ready notifications. Pause on full until ready. Fail the job if ready does not come within 10 s.
- **Pacing:** 4 ms between chunks, 15 ms after each raster row.
- Details: `.research_docs/protocol-51-78.md`, `ble-communication.md`, `printer-hardware.md`.

## Conventions

- Bitmaps are Pillow mode `1` at exactly 384 px wide.
- Pixel convention in the engine: black = 0 (heated, visible), white = 1 (paper). The scanline builder inverts the bits, because the printer wants 1 = black.
- The preview is the engine's bitmap, shown unchanged.
- Design errors raise `DesignError` with `.line` counted from the top of the file, frontmatter included. The bridge turns them into one plain message ("Line N: ..."), which Kotlin shows.
- Printer failures are `PrinterException`; engine failures are `EngineException`. Both carry a plain sentence for the user.
- User-facing text says what happened and what to do next. No bare error codes.

## Prohibitions

- Never send ESC/POS commands. The printer uses the 51 78 protocol only.
- Never build, edit or parse protocol packets in Kotlin. Packets come from Python.
- Never send scanlines faster than the printer can buffer. Pace the writes and pause on buffer-full until ready.
- Never cut a packet short. Cancel only between packets, then feed the paper out and disconnect.
- Never assume the printer is on or in range. Scan, connect and write failures get a plain message and a way to retry.
- Never call Python from Kotlin outside `ChaquopyReceiptEngine.kt`.
- Never let a feature print by its own route.
- Never present the Demo printer as proof that real printing works.
- Never add Google Play Services, analytics, accounts or a server dependency.
- Never commit test output PNGs, keystores (`*.jks`, `*.keystore`, `keystore.properties`), `local.properties`, or APKs. PNGs under `app/src/` and `docs/` (Android resources and docs images) are fine.
- Never commit private hostnames, network addresses, device addresses, email addresses or deployment details.

## Design input format

Markdown files with YAML frontmatter. Elements map to renderer functions:
- `# Heading` → FigletBanner (pyfiglet, `ansi_shadow` by default)
- `##` through `######` → sized Heading elements
- Body text → Paragraph with pixel-measured rich-text runs
- `---` / `!divider(style=...)` → five divider treatments
- Bullets, numbered items, and task items → ListBlock
- `> quote` → BlockQuote (indented with left bar)
- `` ``` code ``` `` → CodeBlock (bordered)
- `!art(path.txt)` → AsciiArt (relative to the design file, with CWD fallback)
- `!image(path[, width=N, dither=...])` → ImageBlock (dithered picture, resolved like `!art`)
- `!icon(name[, size=N, text=N, font=F]): text` → IconRow (Weather Icons glyph beside one line of text; names without the `wi` prefix)
- `!text(...)` → font, size, alignment, and whole-block inverse options
- Inline markers → bold, italic, underline, strike, code, and inverse runs
- `!qr(...)` / `!barcode(kind, ...)` → QR, Code 128, Data Matrix, or PDF417

## Key files

- `PRD.md`: scope, rules, MVP checklist (section 6), roadmap (section 7), non-goals (section 8)
- `docs/superpowers/specs/2026-12-18-android-app-design.md`: approved design
- `docs/android-setup.md`: machine setup, emulator, real phone, first real print
- `python/receipt_bridge.py`: the bridge; start here for any engine change
- `app/src/main/java/com/areimel/receiptprinter/engine/ChaquopyReceiptEngine.kt`: the Python boundary
- `app/src/main/java/com/areimel/receiptprinter/printer/PrintController.kt`: job state machine
- `app/build.gradle.kts`, `gradle/libs.versions.toml`, `pyproject.toml`: build and dependency pins
- `samples/hello_world.md`, `samples/receipt.md`, `samples/styleguide.md`, `samples/debug.md`: sample designs
- `scripts/make_debug_assets.py`: generates the `samples/debug-*.gif` images. Rerun it after editing; never edit the GIFs by hand.

## Scope

The MVP is PRD section 6. Post-MVP work is PRD section 7. Do not start a post-MVP item, or anything in PRD section 8, without the owner's go-ahead. When setup or behaviour changes, update `README.md` and `docs/android-setup.md`.
