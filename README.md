# Receipt Printer for Android

An Android app that prints the current weather, your to-do lists and pictures on an X6h mini Bluetooth thermal printer. Print straight from a phone or tablet. No computer and no server are needed.

> **Status: MVP.** The app has been tested in an Android emulator with its built-in Demo printer. Printing to a real X6h over Bluetooth has **not yet been verified on hardware.** Expect problems on the first real print. The first-print checklist is in [docs/android-setup.md](docs/android-setup.md).

## Features

- **Weather:** current conditions, a "do I need a jacket?" line, moon phase and a 7-day outlook. Uses your phone's location, or a saved city if location is off. Data from Open-Meteo. Units are °F and mph.
- **To-do:** several lists, stored on the phone. Check, add, edit and delete tasks under their `##` sections, or edit the raw Markdown. Finished tasks can be shown or hidden.
- **Photo:** pick a picture, take one with the camera, or share one into the app from another app. Rotate it, adjust brightness and contrast, and choose a dither style.
- **Preview:** every screen shows the exact bitmap that will be printed.
- **Demo printer:** a simulated printer that runs the whole print flow without hardware.

## Screenshots

| Weather | To-do | Photo |
|---|---|---|
| ![Weather slip preview](docs/screenshots/weather.png) | ![To-do list printing to the Demo printer](docs/screenshots/todo.png) | ![Dithered photo preview](docs/screenshots/photo.png) |

Taken in the Android emulator with the Demo printer.

## How it works

The screens and Bluetooth code are Kotlin with Jetpack Compose. The print engine is Python 3.12, the same engine as the author's desktop project, run inside the app with [Chaquopy](https://chaquo.com/chaquopy/). The engine turns Markdown, photos and slips into 1-bit bitmaps and printer packets.

Every feature uses one print path:

```
feature → Markdown or photo → ReceiptEngine → RenderedPrint → PrintController → PrinterLink
```

Protocol packets are built only in Python. Kotlin sends the bytes it is given and compares the few frames it needs for flow control.

Repository layout:

```
app/                      Android app (Kotlin, Jetpack Compose, Material 3)
  src/main/java/com/areimel/receiptprinter/
    engine/               ReceiptEngine: the only Kotlin that calls Python
    printer/              PrinterLink, Bluetooth link, Demo printer, PrintController
    ui/                   theme, app shell, printer sheet, shared print pane
    weather/ todo/ photo/ settings/   one folder per feature
python/                   print engine (Python 3.12), bundled into the app
  receipt_printer/        core engine, fonts and icons
  receipt_weather/        forecast, slip, moon, jacket advice, city lookup
  receipt_todo/           to-do tasks and slip
  receipt_bridge.py       the only Python module the app calls
  tests/                  pytest tests (not bundled into the app)
samples/                  sample Markdown designs
.research_docs/           printer protocol and hardware notes
docs/                     Android setup guide and design notes
PRD.md                    product requirements and roadmap
```

## Build and run

You need JDK 17 or newer (21 is used), the Android SDK, `python3.12` on your PATH, and [uv](https://docs.astral.sh/uv/). [docs/android-setup.md](docs/android-setup.md) walks through a fresh machine step by step.

```bash
git clone https://github.com/areimel/receipt-printer-android.git
cd receipt-printer-android
./gradlew assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

The Gradle build needs to know where the Android SDK is. Set `ANDROID_HOME`, or put `sdk.dir=/path/to/Android/Sdk` in `local.properties` in the repo root. That file is not committed.

## Try it without a printer

1. Open the app and tap the printer chip at the top.
2. Choose **Demo printer**.
3. Go to any tab and tap **Print**.

Progress, Cancel and the Done state all work. The Demo printer prints nothing. It shows the app's flow, not that a real printer works.

## Use a real printer

Keep the app open and on screen until a print finishes. Printing in the background is not built yet, and Android may pause the app if you switch away.

1. Charge the X6h, load 58 mm thermal paper and switch it on.
2. Do **not** pair the printer in Android's Bluetooth settings. The app finds it itself.
3. Make sure it is not connected to another phone, tablet, computer or app.
4. In the app, tap the printer chip, then **Find printers**. Allow Bluetooth when asked.
5. Pick the printer whose name starts with `X6h`.

For a careful first test, follow the [first real print checklist](docs/android-setup.md).

## Tests

```bash
uv sync
uv run pytest                          # Python engine, weather, to-do and bridge tests
./gradlew testDebugUnitTest            # Kotlin unit tests (Bluetooth pacing, print controller, stores)
./gradlew connectedDebugAndroidTest    # on-device engine test; needs an emulator or phone
```

The desktop Python tests use a newer Pillow than the app ships, so rendering can differ slightly between the tests and the device.

## Roadmap

See [PRD.md](PRD.md). Section 6 lists what the MVP includes. Section 7 lists what comes after it, starting with verified real-printer support. Section 8 lists what is out of scope.

## Licence and credits

Code is licensed under the MIT licence; see [LICENSE](LICENSE). Bundled fonts and icon fonts keep their own licences in `python/receipt_printer/assets/`.

Weather data and city lookup come from [Open-Meteo](https://open-meteo.com/). Printer protocol and hardware notes, and the sources they came from, are in [.research_docs/](.research_docs/README.md).
