# Receipt Printer for Android: product requirements

This is the long-term guide for the project. It says what the app is, how it should work, what the MVP holds and what waits. Plans and checklists change; this document should not change often. When it and a plan disagree, fix the plan or raise the question.

The approved design is `docs/superpowers/specs/2026-12-18-android-app-design.md`. This PRD must not contradict it. Where the design marks a choice as the builder's call rather than the owner's, this PRD calls it a **current decision**: it holds until someone revisits it on purpose.

Required reading for any agent working on this repo: this file, then the design doc, then `.research_docs/protocol-51-78.md`.

## 1. Purpose

### What it is

An Android app that prints to the X6h mini Bluetooth thermal printer straight from a phone or tablet. No computer, no server.

The X6h is a cheap "cat printer": 58 mm paper, 384 dots across (48 mm printable), 203 DPI, Bluetooth Low Energy, and a proprietary "51 78" protocol. It has no fonts. Every print is a 1-bit bitmap made on the host.

The app reuses a working desktop Python engine. That engine turns Markdown designs, photos, a weather slip and to-do lists into 1-bit bitmaps and printer packets. The app runs that same engine on the phone, so prints match the desktop.

### Who it is for

- **The owner**, who wants quick prints from the couch: today's weather, a shopping list, a photo.
- **People at a demo**, who should see a phone print a slip in under a minute without setup.
- **Other X6h owners** who find the public repo and build it themselves.
- **Future coding agents**, who extend the app and need clear rules.

### What success looks like

MVP:
- From a fresh install, a user can print the current weather, edit and print a to-do list, and print a photo.
- Every screen shows a preview, and the preview is exactly what prints.
- With no printer at hand, the Demo printer runs the full flow, so the app can be shown on an emulator or a phone alone.
- The public repo builds a debug APK in CI, and its tests pass.

Longer term:
- Verified, reliable printing on real X6h hardware across common Android phones.
- A signed release that people can install without building it.
- The desktop's Markdown design editor and library, on the phone.

## 2. Product principles

1. **The preview is exactly what prints.** The preview is the engine's 384 px bitmap, shown as is. Never a separate "approximate" render.
2. **One print path.** Every feature goes: feature → Markdown or photo → `ReceiptEngine` → `RenderedPrint` (preview PNG + packets) → `PrintController` → `PrinterLink`. No feature talks to Bluetooth itself.
3. **Protocol knowledge lives only in Python.** Packets, CRC, the cancel feed packet and the buffer full/ready frames come from `core/protocol.py`. Kotlin sends bytes and compares bytes. It never builds a packet.
4. **The printer is never assumed to be on or in range.** Scan, connect and write can all fail. Each failure gets a plain message and a way to try again.
5. **Never cut a packet short.** Cancel happens only between packets. Then the app feeds the paper out and disconnects.
6. **Never outrun the printer.** Pace the writes. Pause on buffer-full until ready.
7. **Prints match the desktop engine.** Same parser, renderer, fonts, dithering and slip builders. A design that prints one way on desktop prints the same way here.
8. **Works without Google Play Services.** Location uses the platform `LocationManager` and `Geocoder`. No Firebase, no Play-only APIs. The app must run on de-Googled phones and plain emulators.
9. **Local first.** Lists, settings and photos stay on the device. The only network call is weather (and the one-time city lookup).
10. **Plain words.** Messages say what happened and what to do next. No error codes shown to the user without a sentence.

## 3. How the app works

### App shell

```
┌ Receipt Printer ───── [● Printer ▾] [⚙] ┐
│  ┌──────────── paper preview ─────────┐ │
│  │   exact 384px bitmap from engine   │ │
│  └────────────────────────────────────┘ │
│  feature controls                       │
│  [ Print ]   progress ▓▓▓░░  [Cancel]   │
├─────────────────────────────────────────┤
│   Weather    │    To-do    │   Photo    │
└─────────────────────────────────────────┘
```

- **Three tabs:** Weather, To-do, Photo. Each tab owns its controls. All three share one `PrintPane`: the paper preview, the Print button, progress and Cancel.
- **Printer chip** (top bar): shows the chosen printer and its state (none, connecting, printing, error). Tapping it opens the **printer sheet**.
- **Printer sheet:** scan for printers, pick one, pick the Demo printer, see status and the current job. The chosen printer is remembered.
- **Settings** (gear icon): remembered printer, saved city, print darkness.
- **Look:** Material 3 with a thermal-paper feel. The preview looks like a strip of paper.
- **While printing,** the screen stays on and the app stays open. Leaving the app during a print is not supported in the MVP (see roadmap).

### Weather

Flow:
1. Open the tab. The app asks for location permission the first time.
2. With permission and a fix, it uses the phone's position and the platform `Geocoder` for the place name.
3. Without permission or a fix, it uses the saved city. The city is looked up once through Open-Meteo geocoding (`geocode.py`) and stored as coordinates.
4. The app fetches the forecast from Open-Meteo, builds the slip and shows the preview. A Refresh control fetches again.
5. Print.

The slip (built by `receipt_weather/slip.py`, unchanged from desktop):
- "WEATHER" banner, date, place name.
- Current conditions: large weather icon and temperature, condition name.
- High and low, wind chill or feels-like, rain chance and wind, gusts if any, sunrise and sunset.
- Moon phase with icon and percent lit.
- "Do I need a jacket?": one short line picked from ordered rules (snow, bitter cold, storms, cold rain, freezing, and so on down to "no jacket needed"), based on the next 12 hours.
- A 7-day outlook, one icon row per day: day, high/low, condition, rain chance.
- Units are °F and mph, fixed (as on desktop).

Empty and error states:
- **No network:** "Can't reach the weather service. Check your connection." Keep the last preview if there is one; offer Retry.
- **Location denied, no saved city:** explain that a city is needed and link to Settings to set one.
- **No location fix, no saved city:** same as above.
- **City not found:** "No place called X. Try a nearby larger town."
- **Weather service error or bad data:** plain message, Retry.

### To-do

Flow:
1. Open the tab. Pick a list, or create one. Several lists are supported.
2. Check, add, edit and delete tasks under their `##` sections.
3. "Edit as text" opens the raw Markdown for anything the list view can't do.
4. Toggle "Include finished tasks".
5. The preview updates as the list changes. Print.

Storage: one Markdown file per list in the app's private files (`files/todo/*.md`). Same format as the desktop: `##` headings start sections, `- [ ]` and `- [x]` are tasks, other lines are ignored by the slip.

The slip (built by `receipt_todo/slip.py`): "TODO" banner, today's date, each section with its tasks, and a footer with the open task count. Sections with nothing to print are dropped.

Empty and error states:
- **No lists yet:** a short prompt and a "New list" button.
- **Nothing to print** (all done, finished tasks hidden): Print is disabled with "Nothing to print. All tasks are done." The engine returns no slip in this case.
- **File can't be read or written:** plain message; never silently drop the user's text.

### Photo

Flow:
1. Pick a picture with the system photo picker, take one with the camera, or share one to "Receipt Printer" from another app.
2. Adjust: rotate, brightness, contrast, dither style (Atkinson, Floyd-Steinberg, ordered, threshold). The preview re-renders on each change.
3. Print.

The print: the picture turned, toned, scaled to 384 px wide and dithered to 1-bit by `core/images.py`.

Empty and error states:
- **No picture yet:** buttons for Pick and Camera.
- **Unreadable or unsupported file:** "This picture can't be opened."
- **Very large picture:** the engine's safe loader limits size; show its message.

### Printing (all tabs)

States shown in the `PrintPane` and the printer chip: Idle, Connecting, Printing (with progress), Done, Cancelled, Failed (with message).

| Situation | What the user sees |
|---|---|
| No printer chosen | Print opens the printer sheet. |
| Bluetooth off | "Bluetooth is off." with a button to turn it on (system prompt). |
| Bluetooth permission denied | Explain why it's needed; button to open app settings. |
| No printer found in scan | "No printer found. Make sure it's on and nearby." Offer Scan again and the Demo printer. |
| Connect fails after retries | "Couldn't connect to the printer." Retry. |
| Print cancelled | "Cancelled." Paper fed out, printer disconnected. |
| Buffer-full timeout (no ready in 10 s) | "The printer stopped responding." Job ends as Failed; feed and disconnect are attempted. |
| Connection lost mid-print | "Lost the printer." Job ends as Failed. |
| Render error (bad design, engine error) | The engine's plain message, with the line number when there is one. Print stays disabled. |

## 4. Printer behaviour and rules

Facts (see `.research_docs/protocol-51-78.md` and `printer-hardware.md`):
- Packets: `51 78` header, command, length, payload, CRC8 of the payload (poly 0x07), `FF` trailer.
- Scanlines: command `0xA2`, 48 bytes per 384-dot row. In the engine's bitmaps black is 0; the printer wants 1 = black, so the renderer inverts when building scanlines.
- The printer sends unsolicited buffer-status notifications: full and ready.

BLE link (`X6hBleLink`, a Kotlin port of the desktop `transport/ble.py` behaviour):
- Scan for devices whose name starts with `X6h`.
- Connect with 3 retries.
- Service `ae30`; write characteristic `ae01` (write without response); notify characteristic `ae02`.
- Split each packet into chunks that fit the MTU.
- 4 ms between chunks; 15 ms after each scanline packet.
- On a buffer-full notification, pause until ready. If ready doesn't come within 10 s, fail the job.
- Kotlin recognises full, ready and scanline packets by comparing against bytes from `protocol_constants()`. It does not parse the protocol.
- The pacing and flow-control loop sits behind a small `GattPort` interface so it can be unit-tested on the JVM without Android.

Cancel:
- Cancel only between packets. A packet in flight is always finished.
- Then send the ready-built feed packet from `protocol_constants()` so the printed part clears the tear bar, then disconnect.
- The same applies when the app fails mid-print, as far as the link allows.

Jobs:
- `PrintController` runs one job at a time. Print is disabled while a job runs.
- No queue in the MVP.

Print darkness:
- A setting (energy) stored in DataStore. The engine builds the setup packets; Kotlin only passes the value through. The hardware notes say the speed divisor matters most for darkness on the X6h; tuning this is post-MVP work on real hardware.

Demo printer (`DemoLink`):
- A simulated printer in the printer sheet. It takes the same packets, reports progress at a realistic pace, honours cancel, and can simulate failures for testing.
- Why it exists: the emulator has no Bluetooth printer, public demos may have no printer, and it lets every screen and state be tested without hardware.
- It must be clearly labelled as simulated. It must never be mistaken for a real print.

## 5. Architecture

### Stack

- **Android app:** Kotlin, Jetpack Compose, Material 3. View models per feature; state as Kotlin flows.
- **Engine:** the desktop Python engine, Python 3.12, embedded with Chaquopy. Python packages bundled: `pillow`, `pyyaml`, `pyfiglet`, `pystrich`, `httpx`. Not `click`, `bleak` or `pyserial`.
- **Current decision:** Python 3.12, because it is the version with Chaquopy wheels for Pillow and PyYAML on the build machine.

### The bridge

`python/receipt_bridge.py` is the only Python the app calls. `ReceiptEngine` is the only Kotlin that touches Python. Functions:

- `render_markdown(text, base_dir)`: a Markdown design → preview PNG + packets.
- `render_photo(path, rotate, brightness, contrast, dither)`: a picture → preview PNG + packets.
- `weather_markdown(lat, lon, place)`: fetches the forecast and builds the slip Markdown.
- `todo_markdown(text, include_done)`: list text → slip Markdown, or nothing to print.
- `find_place(name)`: city name → coordinates and display name (Open-Meteo geocoding).
- `protocol_constants()`: buffer full and ready frames, the scanline command byte, a ready-built feed packet for cancel.

Errors come back as one plain-message exception type. Kotlin shows the message.

Rules:
- New features add a bridge function. They do not call other Python modules from Kotlin.
- The engine's `core/` stays the same as desktop. Changes that would make prints differ from desktop need a reason written down.

### Repo layout

```
app/                     Android module (Kotlin, Compose, Material 3)
  src/main/java/com/areimel/receiptprinter/
    engine/              ReceiptEngine: the only Kotlin that touches Python
    printer/             PrinterLink, X6hBleLink, GattPort, DemoLink, PrintController
    ui/                  theme, app shell, PrinterSheet, PrintPane
    weather/ todo/ photo/ settings/   one folder per feature (screen + view model)
python/                  Python roots, added to Chaquopy as a source dir
  receipt_printer/       core engine + assets (fonts, icons), from desktop
  receipt_weather/       forecast, slip, jacket, moon, geocode
  receipt_todo/          tasks, slip
  receipt_bridge.py      the only Python the app calls
  tests/                 pytest: engine, weather, todo, bridge
samples/                 sample Markdown designs
.research_docs/          protocol and hardware notes
docs/                    design docs, Android setup guide
```

Not in this repo: the desktop CLI, desktop Bluetooth/serial transports, the web studio, the server, Docker and deployment files.

### Data storage

- **To-do lists:** Markdown files in app-private storage, `files/todo/*.md`. Plain text so they can later be synced or exported without conversion.
- **Settings:** Jetpack DataStore. Remembered printer, saved city (name and coordinates), print darkness.
- **Photos:** not stored. A picked or shared picture is copied to the cache for rendering and may be discarded.
- No accounts, no analytics, no cloud.

### Permissions

| Permission | Why |
|---|---|
| `BLUETOOTH_SCAN` (API 31+, `neverForLocation`) | Find the printer. |
| `BLUETOOTH_CONNECT` (API 31+) | Connect and write to the printer. |
| `BLUETOOTH`, `BLUETOOTH_ADMIN` (API ≤ 30) | Same, on older Android. |
| `ACCESS_FINE_LOCATION` (API ≤ 30) | Older Android requires it for BLE scans. Explain this when asking. |
| `ACCESS_COARSE_LOCATION` | Weather for where you are. Optional: denying it falls back to the saved city. |
| `INTERNET` | Weather and city lookup. |

No storage permission: the system photo picker and share intents grant access to the chosen picture. Camera capture goes through the system camera app.

Ask for each permission when the feature needs it, not at launch.

### Platform support

- **App id:** `com.areimel.receiptprinter`. **Name:** Receipt Printer.
- **minSdk 26** (Android 8.0). Phones and tablets. (Current decision.)
- **ABIs:** `arm64-v8a` (real phones) and `x86_64` (emulator). (Current decision.) 32-bit ABIs are not built.
- **Licence:** MIT for project code; bundled font licences kept with the fonts.

## 6. MVP scope

Each item is in the MVP. "Done when" is the test.

- [ ] **Python engine pruned into `python/`** — done when `pytest` passes on desktop with no CLI, transport or studio code left.
- [ ] **Bridge** (`receipt_bridge.py`, `geocode.py`) — done when each bridge function has a pytest test and errors arrive as the single plain-message type.
- [ ] **Chaquopy proof** — done when the app renders `hello_world.md` on the emulator with Pillow and pyStrich working.
- [ ] **`ReceiptEngine`** — done when an on-device test renders a sample and gets a 384 px wide PNG and a non-empty packet list.
- [ ] **`X6hBleLink` + `GattPort`** — done when JVM tests cover chunking, both delays, pause on full, resume on ready, the 10 s timeout, and cancel between packets followed by feed and disconnect.
- [ ] **`PrintController`** — done when JVM tests cover every state change, one job at a time, and cancel.
- [ ] **Demo printer** — done when a print on the emulator shows progress, finishes, and can be cancelled.
- [ ] **App shell** — done when the three tabs, printer chip, printer sheet and settings entry work, and the preview has a paper look.
- [ ] **Printer sheet** — done when it scans, lists printers, picks one or the Demo printer, remembers the choice and shows status.
- [ ] **Weather** — done when the slip previews and prints from phone location, and with location denied it uses the saved city.
- [ ] **To-do** — done when a user can create lists; add, check, edit and delete tasks under sections; edit as text; toggle finished tasks; and print. Store has JVM tests.
- [ ] **Photo** — done when pick, camera and share-to-app all lead to an adjustable preview that prints.
- [ ] **Settings** — done when remembered printer, saved city and darkness persist across restarts.
- [ ] **Error states** — done when each row of the printing table in section 3 has a message and a next step.
- [ ] **Docs** — done when README, `CLAUDE.md` and `docs/android-setup.md` (SDK, USB debugging, sideloading, first real print checklist) are written, and the README says real printing is not yet verified.
- [ ] **CI** — done when GitHub Actions runs pytest and JVM unit tests and builds the debug APK, green on `main`.
- [ ] **Public repo** — done when the repo is public with no private hostnames, addresses or emails, under MIT.

Not in the MVP: anything in sections 7 and 8.

## 7. Post-MVP roadmap

Roughly in order. Each item says why it waits.

### Make it real
1. **Verified real-printer support and tuning.** First print on hardware, check pacing, flow control, cancel and darkness presets; fix what breaks. *Waits because the first build had no hardware, only an emulator.* This comes before anything else.
2. **Signed release builds and distribution.** GitHub Releases with a signed APK first, then the Play Store. *Waits until real printing works; shipping an unverified printer app wastes people's paper and trust.*

### Everyday use
3. **Units setting** (°C, km/h). *Waits because the slip and jacket rules are written in °F and mph; changing them needs care and tests.*
4. **Background printing** with a foreground service, so a long print survives leaving the app. *Waits because keeping the app open is enough for short slips and avoids service and notification work.*
5. **Home-screen widget, app shortcuts and scheduled prints** (for example, weather every morning). *Waits on background printing.*
6. **More quick prints** (the desktop's plug-in idea: small slips like a daily quote or calendar). *Waits until the three core prints are solid.*

### The desktop's main feature
7. **Markdown design editor and design library.** Write, preview and save designs on the phone, with the samples as a starting library. *Waits because it is a large UI job; the engine already supports it through `render_markdown`.*

### Connecting to other machines
8. **To-do sync with the desktop** and **printing through a remote print server.** *Waits because it needs auth, conflict handling and network setup, and the MVP is deliberately offline-first.*

### More hardware
9. **Bluetooth serial (SPP) fallback.** *Waits because BLE is the main path and SPP adds a second transport to test.*
10. **Other printer models** (other "cat printers", X6H with capital H). *Waits because each needs its own settings and real-device testing.*

### Reach
11. **Tablet-optimised layouts** (preview beside controls). *Waits because the phone layout works on tablets, just not ideally.*
12. **Accessibility and localisation.** Screen reader labels, contrast, text scaling, translated strings. *Waits for the UI to settle; basic content descriptions should still land in the MVP.*
13. **iOS: out of reach for this architecture.** Chaquopy is Android only, so the Python engine cannot run inside an iOS app this way. iOS would need a full engine rewrite in Swift (or another shared language) and a CoreBluetooth transport. Not planned.

## 8. Non-goals and anti-goals

Non-goals for the MVP (from the design): Markdown design editor, design library, print queue, server mode, iOS, Play Store release, Bluetooth serial.

Anti-goals. The app has failed, even if it technically works, if:
- The preview differs from the print.
- Kotlin builds or edits packets, or a second copy of the protocol appears anywhere.
- A feature prints by its own route instead of the one print path.
- A print overruns the buffer, or a cancel leaves a half-sent packet or paper stuck in the printer.
- The app hangs or crashes when the printer is off, out of range or Bluetooth is off.
- It needs Google Play Services, an account, or a server to work.
- It sends user data anywhere other than coordinates or a city name to the weather service.
- It asks for permissions it doesn't need, or asks for all of them at launch.
- Prints drift from the desktop engine because someone "improved" a copy.
- The repo leaks private hostnames, device addresses or emails.
- The Demo printer is presented as proof that real printing works.

## 9. Quality bar

Tests by layer:
- **Python engine, weather, todo, bridge:** pytest (`python3.12 -m pytest python/tests`). Every bridge function is tested. Weather tests use a fixture, not the live service.
- **Bluetooth pacing and flow control:** JVM unit tests against a fake `GattPort` (`./gradlew testDebugUnitTest`). Timing is tested with a controllable clock, not real sleeps.
- **`PrintController`, stores (to-do files, settings):** JVM unit tests.
- **Engine on Android:** an instrumented test (`connectedDebugAndroidTest`) that renders a sample through Chaquopy.
- **CI** runs pytest, JVM unit tests and the debug APK build on every push.

Manual checks before calling a release ready:
- Each tab previews correctly and prints to the Demo printer with progress and cancel.
- Share an image into the app.
- Deny location and confirm the saved-city fallback.
- Turn Bluetooth off, deny Bluetooth permission, and scan with no printer: each shows the right message.
- On real hardware (once available): the first-print checklist in `docs/android-setup.md`.

Definition of done for a feature:
- It uses the one print path and the shared `PrintPane`.
- Its preview is the engine bitmap.
- Its empty and error states are handled with plain messages.
- Its logic has tests at the right layer, and all tests pass.
- It works on the emulator with the Demo printer.
- Docs are updated if behaviour or setup changed.
- No private details added to the repo.

## 10. Risks and open questions

- **Real Bluetooth printing was not verified on hardware in the first build.** All testing was on the emulator with the Demo printer. The BLE link is a port of working desktop behaviour, but Android's BLE stack differs from bleak. Expect fixes on first contact with the printer. Until then, the README must say real printing is unverified.
- **APK size.** The embedded Python runtime and wheels add roughly 30 to 40 MB. Acceptable for sideloading; may matter for the Play Store. Two ABIs only keeps it down.
- **Python cold start.** Starting Python and importing Pillow takes time on first render. Start the engine early and show a loading state; measure on a mid-range phone.
- **Android BLE quirks across vendors.** MTU negotiation, write-without-response throughput, connection retries and scan throttling vary by phone maker and Android version. The `GattPort` boundary keeps the fixes in one place.
- **Older Android scan rules.** On Android 8 to 11, BLE scans need location permission and location turned on. A user who denies location for weather may also block printer scans. Messages must explain this.
- **Chaquopy and Android Gradle Plugin coupling.** Chaquopy supports specific AGP and Python versions. Upgrading one can break the build. Pin versions and upgrade them together, on purpose.
- **Platform `Geocoder` may be missing.** Without Play Services some devices have no geocoder backend. The place name then needs a fallback (coordinates or the saved city name).
- **Weather service dependence.** The app relies on Open-Meteo for forecasts and city lookup: free, no key, but no service guarantee. If it changes or goes down, weather breaks. Keep the dependency inside `receipt_weather/` so a swap stays small.
- **Fixed °F and mph.** Fine for the owner, odd for most of the world. Tracked as the units setting.
- **Print darkness.** The setting is stored as energy, but the hardware notes say speed matters more on the X6h. How darkness maps to energy and speed is open until tested on paper.
- **Open question:** should the to-do lists be exportable (share as Markdown) before sync exists? Cheap and useful; not yet decided.
