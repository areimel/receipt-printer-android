# Android setup

How to set up a computer to build the app, run it in the emulator, put it on a phone, and make the first real print with an X6h printer. No Android experience is assumed.

Run commands from the repo root. Lines starting with `#` are comments.

## 1. One-time machine setup

You do not need Android Studio. This uses the command-line SDK.

### 1a. Check the basics

- **Java 17 or newer** (21 is used). Check: `java -version`.
- **Python 3.12** on your PATH. Check: `python3.12 --version` must print `Python 3.12.x`. The app bundles packages built for 3.12, so the build needs this exact version.
- **uv**, from https://docs.astral.sh/uv/. Check: `uv --version`.

### 1b. Download the SDK command-line tools

1. Open https://developer.android.com/studio, scroll to **Command line tools only**, and download the Linux zip.
2. Unzip it and rename the inner folder to `latest`:

```bash
mkdir -p ~/Android/Sdk/cmdline-tools
unzip ~/Downloads/commandlinetools-linux-*.zip -d ~/Android/Sdk/cmdline-tools
mv ~/Android/Sdk/cmdline-tools/cmdline-tools ~/Android/Sdk/cmdline-tools/latest
```

### 1c. Set environment variables

Add these lines to the end of `~/.bashrc`, then open a new terminal:

```bash
export ANDROID_HOME="$HOME/Android/Sdk"
export PATH="$PATH:$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin"
```

### 1d. Install the SDK packages

Accept the licences, then install. The download is several gigabytes, mostly the emulator image. Type `y` at each prompt.

```bash
sdkmanager --licenses
sdkmanager "platform-tools" "emulator" "platforms;android-37.2" "build-tools;36.1.0" "system-images;android-35;google_apis;x86_64"
```

### 1e. Create the emulator (once)

```bash
avdmanager create avd -n receipt_test -k "system-images;android-35;google_apis;x86_64" -d pixel_7
```

If asked about a custom hardware profile, answer `no`.

### 1f. Check KVM (Linux)

The emulator needs KVM. Check with `ls -l /dev/kvm`. If you get "Permission denied", add yourself to the `kvm` group and log out and back in:

```bash
sudo usermod -aG kvm "$USER"
```

## 2. Build the APK

```bash
./gradlew assembleDebug
```

The first build is slow (several minutes). The APK is written to `app/build/outputs/apk/debug/app-debug.apk`.

If Gradle says "SDK location not found", create `local.properties` in the repo root with your SDK path:

```
sdk.dir=/home/your-name/Android/Sdk
```

Git ignores this file. Never commit it.

The engine's Python tests run on the computer:

```bash
uv sync
uv run pytest
```

## 3. Run in the emulator

> **Low memory.** On a computer with about 16 GB of RAM or less, Gradle and the emulator running together can freeze the machine. Build first, stop Gradle, then start the emulator.

1. Stop the Gradle daemon: `./gradlew --stop`
2. In its own terminal, start the emulator and leave it open:

   ```bash
   emulator -avd receipt_test -memory 1536 -cores 2
   ```

   Wait for the home screen. The first start takes a few minutes.
3. In a second terminal, check the connection: `adb devices` should show a line ending in `device`.
4. Install and start the app:

   ```bash
   adb install -r app/build/outputs/apk/debug/app-debug.apk
   adb shell monkey -p com.areimel.receiptprinter -c android.intent.category.LAUNCHER 1
   ```

5. Open the printer sheet, choose **Demo printer**, and print from any tab. The emulator cannot reach a real Bluetooth printer.

## 4. Put the app on a real phone

Pick one option.

### Option A: USB cable

1. On the phone, open **Settings → About phone** and tap **Build number** seven times. This turns on Developer options. (On some phones: **Settings → About phone → Software information**.)
2. Open **Developer options** (often under **Settings → System**) and turn on **USB debugging**.
3. Connect with a cable that carries data. A charge-only cable shows nothing in step 4.
4. When the phone asks **Allow USB debugging?**, tick **Always allow from this computer** and tap **Allow**.
5. Check the connection: `adb devices`. The phone must show `device`. If it shows `unauthorized`, unlock the phone and accept the prompt.
6. Install: `adb install -r app/build/outputs/apk/debug/app-debug.apk`

If more than one device is connected, add `-s SERIAL` after `adb`, using the serial from `adb devices`.

### Option B: Wireless debugging (Android 11 or newer)

1. Turn on Developer options and USB debugging, as in Option A.
2. Open **Developer options → Wireless debugging** and turn it on. The phone and computer must share a Wi-Fi network.
3. Tap **Pair device with pairing code**. Then, on the computer:

   ```bash
   adb pair IP_ADDRESS:PAIRING_PORT
   ```

   Enter the six-digit code when asked. Use the address and port your phone shows.
4. On the main Wireless debugging screen, note the connect port. It is not the pairing port:

   ```bash
   adb connect IP_ADDRESS:CONNECT_PORT
   adb devices
   ```

5. Install as in Option A, step 6.

### Option C: Copy the APK to the phone

No computer connection is needed after the copy.

1. Copy `app-debug.apk` to the phone by cable or a file transfer you trust.
2. Open it in the phone's **Files** app. Allow installs from that app when asked, then tap **Install**.
3. Play Protect may warn about apps from outside the Play Store. Choose **Install anyway** only for the APK you built. Never install APKs from people you do not know.

## 5. First real print checklist

Write down what you see at each step.

### Before you start

- The printer is charged and loaded with 58 mm thermal paper, as its manual shows.
- The printer is on and **not** connected to another phone, tablet, computer or app.
- Bluetooth is on for the phone, and the phone is within about one metre of the printer.
- Keep the screen on and the app open while printing. Printing does not continue in the background.

### Steps

1. Open **Receipt Printer**.
2. Tap the printer chip at the top of the screen. This opens the printer sheet.
3. Tap **Find printers** and allow Bluetooth when asked. On Android 8 to 11, turn Location on too, because scanning needs it.
4. Tap the printer whose name starts with `X6h`. The app remembers it.
5. Start with the **To-do** tab, the shortest print. Choose or create a list, check the preview, and tap **Print**.
6. Then **Weather**. It asks for location permission. If you deny it, the app uses the saved city, so set one in Settings first.
7. Then **Photo**. Pick a picture and print it. A long print like this tests the printer's buffer pause.

### What to watch for

- Connection within about 15 seconds of tapping the printer.
- The print finishes with no gaps, stripes or stops.
- **Cancel** works during a long print. The paper feeds out a little, the printer disconnects, and the app shows "Cancelled".
- The print is the right way up, full width, and matches the preview.
- The app ends in the Done state.

### If something fails

1. Note the exact message in the app and what the printer did (lights, paper, sounds).
2. Right after the failure, with the phone still connected to the computer, save the log:

   ```bash
   adb logcat -d > log.txt
   ```

3. Read `log.txt` before sharing it. It can contain device names and addresses.
4. Report the phone model, the Android version, the printer, the steps, the message and the log.

## 6. Troubleshooting

**The printer does not appear in Find printers.**
- Check that it is on, charged and close. If another phone or computer is connected to it, disconnect that device.
- Check that Bluetooth is on, and that the Bluetooth permission is allowed (**Settings → Apps → Receipt Printer → Permissions**).
- On Android 8 to 11, turn Location on.
- Tap **Find printers** again.

**"Couldn't connect to the printer."**
- Switch the printer off and on. Turn Bluetooth off and on on the phone. Move closer, then retry.

**The print stops partway, or says the printer stopped responding.**
- Charge the printer, and check that nothing else is connected to it. Save the log (section 5) and report it.

**The build fails with a Python version error.**
- `python3.12 --version` must print 3.12.x. Install Python 3.12, open a new terminal, and retry.

**The build says a platform or build-tools package is missing.**
- Run the `sdkmanager` line in section 1d again.

**The emulator will not start, or mentions KVM.**
- Check `/dev/kvm` (section 1f).

**The computer or the emulator freezes.**
- Close the emulator (`adb emu kill`), run `./gradlew --stop`, then build before starting the emulator again (section 3).

**`adb devices` shows nothing.**
- Try a cable that carries data and another USB port, and check that USB debugging is on.

**`adb devices` shows `unauthorized`.**
- Unlock the phone and accept the prompt. If it does not appear, turn USB debugging off and on, then reconnect.

**Install fails with "App not installed".**
- The phone has the app from a build made with a different signing key. Uninstall it first with `adb uninstall com.areimel.receiptprinter`. This also deletes the app's saved to-do lists and settings.
