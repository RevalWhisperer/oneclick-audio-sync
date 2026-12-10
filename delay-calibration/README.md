# OneClick Audio Sync

Play the same stereo audio through two Windows outputs. Line them up by ear, save the delay, then start the saved setup with one click.

**Status: source-code preview.** The portable tests cover the delay buffer, saved profiles and stream control with a fake backend. Real Windows audio, the desktop launchers and reconnect behavior still need a hands-on test. This is not an installer or a verified compatibility release.

## What you need

- A Windows 11 x64 PC, two stereo playback devices and Python 3.12 x64 with the `py` launcher and Tcl/Tk.
- A stereo virtual audio cable that exposes a **playback** device and a matching **recording** device. Install it separately; the project does not ship a driver or require a particular cable provider.
- Internet access for first-time dependency installation. The application itself does not use the internet, write audio recordings or change Windows audio defaults.

## Set up once

1. Extract the whole download to a folder you intend to keep. Double-click **Setup.cmd**. It creates an isolated `.venv`, installs the pinned audio dependency and opens the window. No administrator tools are used by the app or scripts. Your separately installed cable may have its own requirements.
2. In your music app, select the cable's **playback** device. If the app has no output picker, use **Settings > System > Sound > Volume mixer > Apps** while the app is playing. Leave the system default alone if you only want to route that app. See [Windows per-app audio guidance](https://support.microsoft.com/en-us/windows/hardware/audio/fix-app-audio-not-working-while-system-sounds-work-in-windows).
3. In OneClick Audio Sync, select the cable's matching **recording** device as the source and identify its **playback** side in the next field. Do not select a microphone. Set A and B to your actual speakers, not virtual cable endpoints. Leave any Windows **Listen to this device** or third-party monitoring of that cable off, so you do not introduce a second playback path or a feedback loop.
4. Turn both speakers down. Use **Test A** and **Test B** individually to confirm each route. Use **Check sync** for both. From your listening position, use **A +10 ms** if A arrives first or **B +10 ms** if B arrives first. Use the 1 ms controls to refine. The controls change a relative offset: adding delay in the other direction first undoes the current offset. If unsure, test both directions and keep the one that brings the clicks together. Wait for playback to restart after each adjustment.
5. Once the clicks sound like one and you have confirmed both outputs work, choose **Play music (preview)**. Play a familiar track and select **Save profile** when satisfied.

## Use it every day

Double-click **Apply saved sync.cmd** and leave the window open. If the app is already open, select **Apply saved sync** inside it. This loads the saved devices and the delay; it does not remeasure alignment or launch your music player. Use **Stop** or close the window when done. To go back to one output without this app, set your music app's output back to your usual speakers. Stopping this program does not undo an app route you set in Windows yourself.

## Troubleshooting

| What you hear or see | First thing to check |
|---|---|
| Clicks work, but music is silent | Verify that the music app is sending to the cable playback side, and that the app's source is the matching recording side. Switch from click mode to music mode. |
| No source blocks, or the click test stays silent | Verify that the cable recording endpoint opens and produces audio. Try playing a track into the cable during the click test; the test substitutes the click for captured audio rather than mixing them. |
| Device unavailable | Reconnect it, then close and reopen the app if the device list is stale. It will not silently choose another device. If a name changed, select it again and save an updated profile. |
| Device name is ambiguous | Give the devices distinct names in Windows and reopen the app. This preview matches exact unique names within WASAPI, not persistent endpoint IDs. |
| Delay changes over time, or buffer alerts keep climbing | Stop and start the profile and recheck. If the gap keeps changing, do not keep saving new offsets. This release has no adaptive clock-drift correction. |
| Sound from two speakers is aligned but behind the video | This aligns speakers to each other, not to the picture. The extra buffering makes it a better fit for music than time-sensitive video or games. |
| Format check fails | Confirm the cable and both outputs support stereo shared-mode playback/capture as applicable. Try matching their default sample rates in Windows and reopen the app. |

## Privacy and limits

OneClick Audio Sync forwards whatever is sent into the selected cable. It does not isolate individual apps that share that cable. It keeps PCM in memory and saves just the selected device names and the relative offset to `%LOCALAPPDATA%/OneClickAudioSync/profile.json`. Keep profiles local when posting bug reports. To remove the program, close it, restore any per-app routes you set manually, and delete the extracted folder and the local profile folder.

This is a stereo duplicator, not a surround decoder, EQ, or sample-accurate sync measurement tool. The 1 ms control is a setting increment, not a promise of 1 ms acoustic accuracy. Connection changes, clock drift and device buffering can affect results. The app uses bounded buffers and warns about discontinuities rather than silently claiming sync. Missing or ambiguous devices are rejected before replacing the current stream when detected during validation. If a new stream fails after opening starts, playback stops and the saved profile remains intact.

## Developer notes

- `app.py`: desktop controls, local profile and single-instance launch.
- `audio_engine.py`: one stereo WASAPI capture stream, two output streams and generated test clicks using the same render path as music. Uses [sounddevice raw streams](https://python-sounddevice.readthedocs.io/en/0.5.3/api/raw-streams.html) and [shared-mode format conversion settings](https://python-sounddevice.readthedocs.io/en/0.5.3/api/platform-specific-settings.html).
- `sync_core.py`: signed offset, exact-name validation, profile storage, click generation and bounded PCM FIFOs. At startup each FIFO targets a common 150 ms queue plus its selected extra delay. Callback scheduling and endpoint buffering add their own timing.
- `tests/`: dependency-free automated checks. Run `python -m unittest discover -s tests -v` from the project folder.
- `docs/Windows-test-checklist.md`: hands-on release checks still to run.

If you share the repo, choose a license before accepting contributions. None has been selected in this source preview.
