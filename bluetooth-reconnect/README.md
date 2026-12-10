# OneClick Audio Sync: Bluetooth reconnect preview

A small Windows tool that lists already paired classic stereo audio devices, indicates whether Windows reports them connected, and attempts a disconnect/reconnect of the device you select. This is separate from the earlier delay and routing prototype. No virtual cable, default audio change, or hardware-specific preset is used. It is source code, not a tested installer.

## Run it

1. Use Windows 11 x64 with 64-bit Python 3 and Tcl/Tk. Pair and connect the playback device in Windows first.
2. Get the separately distributed BluetoothDevicePairing.exe from the [upstream releases](https://github.com/PolarGoose/BluetoothDevicePairing/releases). Extract its entire release if it contains support files. Use helper version 13.0. Both commands pass `--type Bluetooth`. The helper is not bundled or installed automatically. The picker can be tested without it.
3. Open **Open Bluetooth Sync.cmd** (or run `py -3 app.py`). Select the device and use **Choose helper** to select the executable. Only choose a copy you trust; it runs locally with your account's privileges.
4. Select **Reconnect for sync**. The app requests an audio disconnect, waits until Windows reports the device disconnected, then attempts to reconnect the same already paired address. Check playback afterwards. If the device remains disconnected after a failed attempt, try **Reconnect only** or use Windows Bluetooth settings.

## Scope and limitations

- Only classic Bluetooth devices with an enabled A2DP sink service are shown. This is not a general Bluetooth or LE Audio picker. A speaker set may appear as one target if Windows presents it as one Bluetooth device.
- The picker uses Windows classic Bluetooth enumeration and the list of enabled services. A device-wide link flag is not a stereo endpoint check. If another profile keeps the link alive or the device reconnects between polls, the app will not claim it saw a full device disconnect. It does not toggle the adapter, remove a pairing, disable the Bluetooth service or touch other selected devices.
- For connect, the external helper uses a command named `pair-by-mac`. The upstream project documents connecting an already paired audio device this way. This app rechecks the paired flag before calling it and never issues an unpair command. If Windows unexpectedly prompts to pair, cancel and check the device in Settings.
- Reconnection is not proof that the audio endpoint is ready or that timing is aligned. This build does not touch your player/mixer, measure delay, or reapply a delay profile. It does not log or upload device addresses; selected device and helper are session-only.
- A real Windows/Bluetooth acceptance test is pending. Test device listing, cycle with music paused, recovery from a powered-off device, and then the effect on actual timing. If the cycle does not work on your hardware, stop and use Windows Settings rather than escalating privileges or removing pairings.

## Sources and tests

- [Windows Bluetooth enumeration](https://learn.microsoft.com/en-us/windows/win32/api/bluetoothapis/nf-bluetoothapis-bluetoothfindfirstdevice)
- [Windows enabled service enumeration](https://learn.microsoft.com/en-us/windows/win32/api/bluetoothapis/nf-bluetoothapis-bluetoothenumerateinstalledservices)
- [Reconnect helper documentation](https://github.com/PolarGoose/BluetoothDevicePairing)
- Run `python -m unittest -v` to exercise the selection and reconnect state machine with simulated devices. These tests do not exercise Windows APIs or the external helper.
