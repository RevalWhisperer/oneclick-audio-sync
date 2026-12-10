# Windows acceptance checklist

These checks are pending. Record pass/fail, Windows build, audio transport, helper version and redacted diagnostics. Do not include device identifiers, settings files or personal paths.

- [ ] Run the demo with no helper selected. Confirm the demo reconnects and never changes real Bluetooth or audio settings.
- [ ] Open the dashboard with a paired classic stereo device. Check that connected devices are shown first and that identical names remain separate.
- [ ] Select a trusted helper. Disconnect and reconnect the chosen device with music paused. Check that another connected device remains untouched.
- [ ] Save the setup, close the dashboard, and use the saved-reconnect launcher. Repeat with the speaker already disconnected and after powering it off. Confirm error messages and manual recovery.
- [ ] Test moved or modified helper detection before issuing any Bluetooth action.
- [ ] Check that the delay handoff is off by default. Enable it only after saving a delay profile. Test the case where the endpoint is slow to return and the case where the delay app is already open.
- [ ] Copy diagnostics and verify that no names, addresses or paths are present.
- [ ] Forget setup and verify that the device remains paired and the optional delay profile remains available.
