# Android Receipt Printer App: design and build plan

## Context

Printing on the X6h thermal printer needs a desktop or the homelab today. The goal is an Android app that prints straight from a phone or tablet: **current weather**, an **editable to-do list**, and **pictures**. This session should end with a working MVP, ready for basic use and public demos, published as a new **public** GitHub repo `areimel/receipt-printer-android` (the desktop repo `areimel/receipt-printer` is private and stays untouched).

Starting point: this folder is a plain copy of the desktop repo (no git). The machine has Java 21, Node, `gh` (signed in as `areimel`), Python 3.12 and 3.15, KVM. It has no Android SDK, `adb` or Gradle.

## Decisions

Chosen by Alec:
- **Approach:** native Kotlin app that runs the existing Python engine inside it (Chaquopy).
- **Testing this session:** emulator only. Real Bluetooth printing cannot be verified in an emulator.
- **Repo contents:** engine + weather/todo logic + samples + protocol research. No studio, Docker, deploy guide or homelab details.
- **Weather location:** phone location, with a saved city as fallback.

Approaches considered:
| Approach | Trade-off | Verdict |
|---|---|---|
| Kotlin + embedded Python engine | Reuses parser, renderer, dithering, slips and tests; identical prints. App 30 to 40 MB larger, two languages | **Picked** |
| Full Kotlin rewrite | Smallest app, one language; rewrites about 2,400 lines, prints differ slightly | Too much for one session |
| React Native / Capacitor+Svelte | No Python reuse, native add-ons for Bluetooth and drawing | Rejected |

My calls (correct any of these):
- App name **Receipt Printer**, id `com.areimel.receiptprinter`, minSdk 26, phones and tablets.
- Python **3.12** inside the app (the only installed version with Chaquopy Pillow and PyYAML wheels); ABIs `arm64-v8a` + `x86_64`.
- Android command-line SDK in `~/Android/Sdk`, with `ANDROID_HOME` and PATH lines added to `~/.bashrc`. No Android Studio needed.
- A built-in **Demo printer** (simulated): runs the full print flow with no hardware. It makes emulator testing and public demos possible.
- Todo lists live on the phone only (`files/todo/*.md`, same Markdown format as desktop). No homelab sync.
- Pictures from the photo picker, the camera, or "Share to Receipt Printer" from other apps.
- Printing runs while the app is open (screen kept on). No background service in the MVP.
- Work on `main` (brand-new repo, nothing to review against). **MIT licence** for our code; bundled font licences kept.
- Publishing at the end (chosen by Alec): public repo with a CI workflow that builds the debug APK. No release this session; the README says real printing is not yet verified.

- Weather stays in °F and mph as on desktop (hard-coded in `forecast.py`). A units setting is a later feature.
- Hard to change after publishing, so check these three: repo name `areimel/receipt-printer-android`, app id `com.areimel.receiptprinter`, MIT licence.

Reviewer findings folded in:
- Kept tests that import `cli/`, `transport/` or click (`test_styleguide.py`, `test_orientation_test.py`, parts of `test_parser_errors.py`, weather/todo CLI tests) are rewritten against the core API or removed. `core/orientation_test.py` is removed with its test.
- The bridge builds `weather_markdown` fresh from `fetch_forecast` + `build_slip`; `quick.py`, `config.py` and `cli.py` are removed.
- The exact-match rule for buffer full/ready frames moves out of `transport/ble.py`: `protocol_constants()` hands Kotlin the two frames, the scanline command byte and a ready-built feed packet for cancel. Kotlin only compares bytes.
- Chaquopy pip list: `pillow`, `pyyaml`, `pyfiglet`, `pystrich`, `httpx`. Not `click`, `bleak`, `pyserial`.

Non-goals: Markdown design editor, design library, print queue, server mode, iOS, Play Store release, Bluetooth serial (SPP).

## Design

```
┌ Receipt Printer ───── [● X6h-0B5C ▾] [⚙] ┐   printer chip opens the printer sheet
│  ┌──────────── paper preview ──────────┐ │   (scan, pick, Demo printer, status)
│  │   exact 384px bitmap from engine    │ │
│  └─────────────────────────────────────┘ │
│  feature controls (refresh / tasks / tone)│
│  [ Print ]   progress ▓▓▓░░  [Cancel]    │
├──────────────────────────────────────────┤
│   Weather    │    To-do     │   Photo    │
└──────────────────────────────────────────┘
```

Repo layout after pruning:
```
app/                         Android module (Kotlin, Jetpack Compose, Material 3)
  src/main/java/com/areimel/receiptprinter/
    engine/      ReceiptEngine: the only Kotlin code that touches Python
    printer/     PrinterLink interface, X6hBleLink, DemoLink, PrintController
    ui/          theme, app shell, PrinterSheet, PrintPane (shared preview + print)
    weather/ todo/ photo/ settings/    one folder per feature (screen + view model)
python/                      Python roots, added to Chaquopy with srcDir("../python")
  receipt_printer/core + assets   (unchanged from desktop)
  receipt_weather/  forecast, slip, jacket, moon (+ new geocode.py)
  receipt_todo/     tasks, slip
  receipt_bridge.py the only Python the app calls
  tests/            kept engine/weather/todo tests + bridge tests (pytest on desktop)
samples/  .research_docs/  docs/
```

One path for everything, as on desktop: `feature → Markdown or photo → ReceiptEngine → RenderedPrint(preview PNG, packets) → PrintController → PrinterLink`.

- **`python/receipt_bridge.py`**: `render_markdown(text, base_dir)`, `render_photo(path, rotate, brightness, contrast, dither)`, `weather_markdown(lat, lon, place)`, `todo_markdown(text, include_done)`, `find_place(name)`, `protocol_constants()`. Each render returns PNG bytes plus the packet list. Errors come back as one plain-message exception type. Reuses `parse_document` (`core/markdown_parser.py`), `render_design`/`image_to_packets`/`pad_for_print` (`core/renderer.py`), `load_image`/`render_photo`/`PhotoOptions` (`core/images.py`), `fetch_forecast` + `build_slip` (weather), `slip_from_text` (todo).
- **DRY rule for the protocol:** packets, CRC, the cancel feed packet and the buffer full/ready frames come from Python (`core/protocol.py`) through `protocol_constants()`. Kotlin never rebuilds packets.
- **`X6hBleLink`**: Kotlin port of the *behaviour* of `transport/ble.py`: scan for names starting `X6h`, connect with 3 retries, service `ae30`, write `ae01` without response, notify `ae02`, chunk to MTU, 4 ms between chunks, 15 ms after each scanline, pause on buffer-full until ready (10 s timeout), cancel only between packets then feed and disconnect. The pacing loop sits behind a small `GattPort` interface so it is unit-tested without Android.
- **`PrintController`**: one job at a time; state flow `Idle / Connecting / Printing(progress) / Done / Cancelled / Failed(message)`.
- **Weather:** platform `LocationManager` + `Geocoder` (no Google Play Services); if permission is denied or there is no fix, the saved city (looked up once via Open-Meteo geocoding in `geocode.py`).
- **To-do:** several lists; check, add, edit, delete tasks under their `##` sections; "Edit as text" for the raw Markdown; option to include finished tasks.
- **Photo:** rotate, brightness, contrast, dither style; preview re-renders on change.
- **Settings (DataStore):** remembered printer, saved city, print darkness (energy).
- Removed from the copy: `apps/`, `compose.yaml`, `deploy/`, `.env.example`, `.dockerignore`, `uv.lock`, old `docs/superpowers/*`, `projects/designs`, `transport/`, `cli/`, `delivery.py`, `quick.py`, click-based weather/todo CLI, config and studio files, and their tests. `CLAUDE.md` and `README.md` rewritten for the Android app. Printer address and homelab names scrubbed.

## Build order

Only I run Gradle and the emulator (13 GB RAM; parallel Gradle runs would collide). Subagents write code against contracts I put in the skeleton; I compile and send fixes back.

**Step 0, me:** write this design to `docs/superpowers/specs/2026-12-18-android-app-design.md`, `git init`, first commit.

**Wave 1 (3 agents + me):**
| # | Model | Assignment | Owns |
|---|---|---|---|
| 1 | Sonnet | Prune and restructure the Python into `python/`, one `pyproject.toml`, kept tests green | `python/`, `samples/`, removals |
| 2 | Sonnet | `receipt_bridge.py`, `geocode.py` and their tests (after #1) | `python/receipt_bridge.py`, `python/receipt_weather/geocode.py`, tests |
| 3 | Haiku | Licence files, `.gitignore`, privacy scrub of kept docs | `LICENSE`, `.gitignore`, `.research_docs/` |
| 3b | Opus | **`PRD.md` in the repo root** (requested by Alec): the long-term guide. Covers purpose and users, how the app should work (screens, the one print path, printer behaviour and its rules), architecture and the Kotlin/Python split, what the MVP includes, what is saved for post-MVP (design editor and library, units setting, background printing, list sync with the desktop/homelab, Bluetooth serial, signed release and Play Store, iOS, more quick prints), quality bar and open risks (real-printer verification). Written from the approved design doc; it must not contradict it. Later agents get `PRD.md` as required reading | `PRD.md` |
| me | | Install SDK, emulator image and AVD; Gradle project with Chaquopy; **proof on the emulator** that Python + Pillow render `hello_world.md`; contract files (`ReceiptEngine`, `PrinterLink`, `PrintController`, `PrintPane`, `SettingsStore` signatures) | Gradle files, skeleton |

If the proof fails (Chaquopy, Pillow or pyStrich won't run), I stop and come back to you before building further.

**Wave 2 (10 agents, parallel):**
| # | Model | Assignment | Owns |
|---|---|---|---|
| 4 | Opus | `X6hBleLink`, `GattPort`, pacing/flow-control unit tests, permissions helper | `printer/ble/*` |
| 5 | Sonnet | `PrintController`, `DemoLink`, tests | `printer/*` (not `ble/`) |
| 6 | Sonnet | `ReceiptEngine` implementation + on-device test | `engine/*`, `androidTest/` |
| 7 | Sonnet | App shell: theme (thermal-paper look), navigation, top bar, `PrinterSheet`, `PrintPane` | `ui/*`, `MainActivity` |
| 8 | Sonnet | Weather feature | `weather/*` |
| 9 | Sonnet | To-do feature + file store tests | `todo/*` |
| 10 | Sonnet | Photo feature, camera, share target | `photo/*` |
| 11 | Sonnet | Settings screen + DataStore | `settings/*` |
| 12 | Haiku | README, new `CLAUDE.md`, `docs/android-setup.md` (SDK, USB debugging, sideloading, first real print checklist) | docs |
| 13 | Haiku | GitHub Actions workflow (pytest, unit tests, debug APK), launcher icon | `.github/`, `res/mipmap*` |

**Wave 3:** I integrate, build and run on the emulator; then #14 Opus independent code review, #15 Haiku pre-publish scan for private details, and up to 3 Sonnet fix agents if needed. Total about 15 to 18 (large: 10 to 20).

**Checkpoints** (large, 5 to 10+, tagged `[android-receipt-printer-app]`): design doc + pruned repo → Python bridge → Gradle/Chaquopy skeleton with proof → printer layer → app shell → weather → to-do → photo → settings → docs + CI → review fixes.

## Verification

- `uv run pytest` (or `python3.12 -m pytest python/tests`): engine, weather, todo and bridge tests pass.
- `./gradlew testDebugUnitTest`: BLE pacing/flow control, PrintController, todo store.
- `./gradlew assembleDebug connectedDebugAndroidTest` on the emulator: the engine renders a sample on Android.
- Manual run on the emulator with `adb`: each tab shows a correct preview and "prints" to the Demo printer with progress and cancel; share an image into the app; deny location and confirm the saved-city fallback. Screenshots sent to you.
- Before publishing: grep the repo for the tailnet name, homelab host, printer address and email.
- `gh repo create areimel/receipt-printer-android --public --source . --push`, then confirm CI is green. No release.
- **Not verifiable this session:** real Bluetooth printing. The final report will say so, and `docs/android-setup.md` will give the steps to install the APK on your phone and run the first real print.
