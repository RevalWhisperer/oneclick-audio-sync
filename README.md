<img width="1536" height="1024" alt="Intro" src="https://github.com/user-attachments/assets/0609c726-4c7e-4a3e-98a0-9b3ebcd18b9f" />
# OneClick Audio Sync

**Play through your laptop speakers and Bluetooth speakers together. Get back to your setup when the sound drifts or a speaker reconnects.**

Windows utility by **RevalWhisperer** · **v121 source preview**

Ever played the same music through your laptop and a Bluetooth speaker, only to hear two versions of every beat? Or got everything sounding right, then lost that alignment after a speaker went to sleep? OneClick Audio Sync puts the recovery steps in one place: reconnect your speakers, request a Voicemeeter audio-engine restart, and switch a chosen output between zero and your tuned delay.

**Voicemeeter does the mixing. OneClick handles recovery and delay controls.** This is for people who already have, or want to build, a multi-output playback setup. It is not a Bluetooth driver, a way to force unsupported simultaneous connections, or an automatic drift corrector.

[Quick start](#quick-start) · [Setup examples](#setup-examples) · [Controls](#dashboard-controls) · [Desktop shortcuts](#desktop-shortcuts) · [Troubleshooting](#troubleshooting) · [Build and publish](#build-and-publish)

## Quick start

### Choose a download

| Package | What it contains | How to start |
| --- | --- | --- |
| Source ZIP or Git checkout | Dashboard, tools, tests, and build scripts | With 64-bit Python 3.12 and Tk installed, extract the package and run `Open Dashboard.cmd`. |
| Portable Windows x64 build | EXE and its bundled runtime, when available as a release asset | Extract the **entire** ZIP and run `OneClickAudioSync.exe`. Keep `_internal` beside it. You do not need a separate Python installation. |
| Demo | Simulated speaker controls | Run `Try Demo.cmd` from source. You can try group reconnect without touching real Bluetooth devices. |

For Bluetooth controls, get [BluetoothDevicePairing **13.0** from PolarGoose](https://github.com/PolarGoose/BluetoothDevicePairing/releases), extract it, and point **Choose helper** at its EXE. The helper is not bundled. Pair your speakers in Windows first. The dashboard targets already-paired **classic Bluetooth audio** devices; it does not expose Bluetooth LE Audio, even though the upstream helper supports additional device types.

For mixer routing and the engine/delay controls, install [Voicemeeter Banana](https://vb-audio.com/Voicemeeter/banana.htm) separately and leave it running. The app uses the Remote DLL installed with Voicemeeter; it does not install or bundle that DLL. You can still use Bluetooth-only reconnect without Voicemeeter, and you can use the Voicemeeter delay controls without a Bluetooth helper.

## Setup examples

| What Windows actually sees | Example Voicemeeter routing | Which reconnect mode to use |
| --- | --- | --- |
| Laptop + one Bluetooth speaker | A1 = laptop speakers; A2 = Bluetooth speaker | Single device |
| Laptop + two speakers paired to each other and presented as one output | A1 = laptop speakers; A2 = the paired speaker endpoint | Single device; the speakers manage their own pairing |
| Laptop + two independently connected Bluetooth playback outputs | A1 = laptop speakers; A2 = speaker 1; A3 = speaker 2 | Experimental speaker group, **only if both outputs can play at the same time** |
| Bluetooth speakers only | Assign their available Windows playback outputs to the hardware buses you use | Single or group, depending on the devices exposed to Windows |

### Route the same sound to all outputs

1. Get sound out of each intended endpoint separately first. Check that the laptop and each independently connected speaker appear as playback options.
2. In Voicemeeter Banana, assign the physical devices to **Hardware Out A1/A2/A3** as appropriate. Send the player to **Voicemeeter Input**, either in the player itself or using your Windows audio output settings.
3. On the Voicemeeter virtual input strip receiving that player, enable the **A1/A2/A3** routes you assigned. Play a short clip and solo or mute outputs in turn to confirm that the sound is actually coming from each intended device. The OneClick Bluetooth picker does not list the laptop's internal speakers or assign mixer outputs.

See the [Voicemeeter Banana manual](https://vb-audio.com/Voicemeeter/VoicemeeterBanana_UserManual.pdf) for hardware output and virtual input setup. Banana provides three physical output buses. The OneClick delay picker also shows A4/A5 for layouts that expose those buses; those are not extra outputs in Banana.

### Align what you hear

Use a recording with clear transients, such as a click track. Listen from your usual position. If the laptop sound arrives first, add **Monitoring Synchro Delay** to the laptop's physical bus in Voicemeeter, not to the speaker already arriving last. With three outputs, compare them in pairs against the latest-sounding output. Change one bus at a time, listen again, and keep the offset that works for your setup. For example, **170 ms on A1** is an illustration of an offset, not a default or a recommendation for every speaker. The [Remote API](https://download.vb-audio.com/Download_CABLE/VoicemeeterRemoteAPI.pdf) documents the per-output delay parameter.

A **steady offset** is what a fixed delay can compensate for. A gap that **keeps changing while you listen** is different: a saved delay may line the speakers up now and not later. Reconnect and restart can help you re-establish the setup, but won't lock separate devices to a common clock. Aligning speakers with each other also does not guarantee lip sync with video. If the delay keeps moving, try one Bluetooth endpoint or a speaker-managed pair instead of repeatedly chasing the slider.

## Dashboard controls

### Bluetooth: one device or a group

| Control | Behavior and when to use it |
| --- | --- |
| **Refresh** | Updates the list of paired classic audio devices and their reported connection state. Use after pairing or changing availability. Same-name speakers are tracked by address, not by the label; test each one individually if you need to identify it. |
| **Choose helper** | Selects the external v13.0 helper. The app records its fingerprint and checks it before running. Choose it again deliberately after replacing or moving the executable. |
| **Reconnect** | Cycles a connected device: request disconnect, wait for Windows to report it down, then reconnect without removing the pairing. If the disconnect isn't confirmed, it does not send the next command. |
| **Reconnect only** | For an already disconnected selection. Attempts to bring the paired link up without first asking it to disconnect. |
| **Save setup** | Remembers the current single-device setup for `Reconnect saved device.cmd` and the corresponding portable launcher. Not required as a separate step when creating a combined shortcut. |
| **Forget setup** | Clears the saved dashboard setup, not Windows Bluetooth pairings. It is not a reset of Voicemeeter, delay backups, or the calibration profile. |
| **Reconnect selected speakers** | In the speaker-group panel, click at least two rows to select them. The app cycles connected speakers one at a time and attempts connection only on offline ones. It checks that all selected links are up at the end; it leaves unselected devices alone. |
| **Reconnect group + Restart Engine** | Checks that Voicemeeter is reachable, reconnects the group, lets the endpoints settle, checks the selected links again, and sends **one** restart request. If the batch fails or a link drops before the final check, the restart is skipped. Earlier completed operations aren't undone. |

Group selections are session-only. The group operation does not configure stereo pairs, set left/right channels, or play audio to multiple devices by itself. Windows reporting a link connected is not proof that the audio endpoint is ready or audible.

### Voicemeeter controls

- **Restart Audio Engine** sends `Command.Restart` to the running mixer without cycling Bluetooth or closing Voicemeeter. The app keeps the Remote connection open briefly after sending the request. It can report submission, not completion; listen for normal playback afterward.
- **Reconnect + Restart Engine** runs the single-device recovery and then requests the restart. Start here if one Bluetooth path worked before sleep or reconnection. Neither combined action loads a mixer preset or automatically tunes delays.
- **Voicemeeter output** chooses the physical output for the delay actions below; it does not retarget an existing desktop shortcut. A1 is preselected, but use the bus where you actually applied the delay.
- **Remove Delay now** saves that bus's current nonzero value locally, sets it to **0 ms**, and reads the value back. If saving fails, the app does not zero the live setting. Repeating the action at zero preserves the existing backup.
- **Restore Delay now** reapplies the remembered value to the same bus and verifies readback. It does not overwrite a different nonzero delay you entered manually.
- **Set Restore Value** stores an offset manually without applying it. Use this if an older version cleared your delay before it could be saved. Then select **Restore Delay now**. The app cannot reconstruct a previous delay from a value of zero.

### Desktop shortcuts

Choose a **Shortcut mode** next to **Add desktop shortcut**. Click once for each desktop icon you want. Adding a shortcut does not run it. No separate **Save** or **Refresh** is needed.

| Mode | What happens when you run the icon |
| --- | --- |
| **No Delay** | Backs up the selected physical bus's nonzero delay and sets that bus to zero. For example, use it when returning to laptop-only listening. It does not mute or disconnect the Bluetooth outputs. |
| **Added Delay** | Restores the saved delay for that bus. Useful when going back to mixed playback. It does not reconnect speakers or create a delay value if none is saved. |
| **Bluetooth + Restart** | Reconnects one saved device and requests a Voicemeeter engine restart. Creation saves the current Bluetooth selection automatically; this is not a group shortcut. Close the open dashboard before running this icon. |

Both delay icons use the bus selected **when they were created**. They need Voicemeeter running but no Bluetooth helper. Keep the app in a permanent folder once you use its icons. If you move the app or switch from source to portable, recreate the icons from that copy to update their targets.

### Optional: separate two-output delay calibration

**Open delay calibration** launches a different playback path, not another Voicemeeter setting. It takes stereo audio from a virtual cable and sends it to **two** WASAPI outputs with an adjustable relative offset. The [calibration guide](delay-calibration/README.md) covers the cable, input/output selection, click test, signed delay and saved profile. In source mode, run `delay-calibration/Setup.cmd` first; the portable build bundles the Python audio dependencies, **not** the virtual cable driver.

**Launch saved delay profile after reconnect** applies to the normal single-device reconnect controls. It launches the separate calibration app with its saved profile; it does not restore a Voicemeeter bus delay or run after group/combined mode. Start with one routing method. Feeding the same devices through both paths can make it harder to tell which delay you're hearing.

## Troubleshooting

| What you see or hear | What to check first |
| --- | --- |
| Only one paired device appears | If two physical speakers are linked to each other and Windows sees one endpoint, use normal reconnect. Otherwise, check that Windows has paired and exposed each independently as a classic audio device. |
| A group member drops out | Confirm the outputs can stay connected together in Windows before trying again. Test each individually, then both at once. The app cannot add adapter or speaker capabilities. |
| Connected but silent | Check the selected hardware output and the source strip's A-bus buttons in Voicemeeter. Test the endpoint on its own before changing delay. |
| Engine restart requested, but nothing changes | Try the dashboard's standalone restart, then compare with Voicemeeter's own **Menu → Restart Audio Engine**. A successful API submission isn't proof that playback recovered. |
| Remote DLL not found | Confirm the manufacturer's Voicemeeter package is installed. The app looks for its installed Remote DLL; don't copy in an unrelated DLL. |
| Helper rejects arguments or returns `-1` | Check that the selected helper is **13.0**. Use **Helper output** to read its actual error. The classic audio commands pass `--type Bluetooth`; do not substitute the LE entry. |
| No restore value | Select the correct bus. Remove must first capture a nonzero value, or you can enter the previous value once via **Set Restore Value**. |
| Shortcut doesn't run after updating | Recreate it from the current extracted copy. Check that its target still exists and Voicemeeter is open for delay actions. |
| Bluetooth works, but timing is still off | Test each source separately, then retune the earlier bus. If timing changes continually, don't assume a fixed offset will hold. |

Use **Copy diagnostics** for a summarized session log. **Helper output** can contain device names, addresses, or paths; review it before sharing. Do not upload runtime profiles. Dashboard settings, calibration profile, and per-output delay backups are kept locally under `%LOCALAPPDATA%\OneClickAudioSync`. To remove the app, close it, restore any audio routing or delay you changed, and delete the extracted folder and its shortcuts. Delete local settings only if you no longer need your saved setup and restore values.

## Build and publish

- **Build locally:** With Python 3.12 x64 on Windows, run `Build portable on Windows.cmd`. The build creates a self-contained app folder, runs startup checks, and produces `dist/OneClick-Audio-Sync-v121-Windows-x64.zip` and its `.sha256` file. Keep the EXE and `_internal` together. See the [PyInstaller manual](https://pyinstaller.org/) for how the runtime is bundled.
- **Build with GitHub Actions:** Commit the contents of the project folder with `.github/workflows/` at repository root. On the default branch, open **Actions → Build Windows portable ZIP → Run workflow**. Download the artifact after the run passes and extract the portable ZIP and checksum. See [GitHub's workflow guide](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).
- **Release:** Follow the [publishing checklist](docs/PUBLISHING.md). Test the exact portable artifact on Windows before attaching it to a `v121` prerelease. A Windows startup check is not a hardware test.

## Project status and credits

**By RevalWhisperer.** This is an independent Windows utility, not part of Microsoft, VB-Audio, or PolarGoose. [BluetoothDevicePairing](https://github.com/PolarGoose/BluetoothDevicePairing) and [Voicemeeter](https://vb-audio.com/Voicemeeter/banana.htm) are separate projects. See their own terms. No project license has been selected in this package; do not describe it as open source until the maintainer chooses one.

Single-device reconnect was exercised on the development setup. Automated tests cover command construction, group sequencing and link-loss handling, delay backup/restore and shortcut selection. Live multi-speaker playback, Voicemeeter restart behavior and desktop shortcut creation should be tested on the target Windows configuration. [Validation notes](docs/validation.md) · [Changelog](CHANGELOG.md)
