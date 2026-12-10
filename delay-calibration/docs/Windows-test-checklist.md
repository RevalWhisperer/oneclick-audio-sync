# Windows acceptance checklist

Record pass/fail, Windows build, output types, common rate and the reported alert count. Omit personally identifying device names and paths. These checks are pending; passing portable unit tests is not a substitute.

- [ ] Extract to a folder with spaces, run Setup.cmd, open the UI, and verify the two launch scripts.
- [ ] Route one player to a stereo virtual cable; verify direct playback still works in an unrelated app.
- [ ] Test A and B independently, then both together. Check that a delay change in each direction audibly moves the intended output.
- [ ] Save, close, and launch Apply saved sync.cmd. Compare clicks and music before and after relaunch.
- [ ] Trigger the launcher while already open; verify that no duplicate playback pipeline starts.
- [ ] Try identical or missing outputs and the selected cable as a destination; verify that the app refuses them.
- [ ] Disconnect and reconnect each output in turn; verify no silent reroute, then retry from a fresh app instance. Check sync again.
- [ ] Leave playback running for at least 30 minutes on two wired endpoints, then on one wired and one Bluetooth endpoint. Note any changing offset, dropouts or rising buffer alerts.
- [ ] Try an alternate sample rate and a configuration that rejects stereo. Verify a useful error and a clean stop.
- [ ] Restore the source app's prior output. Confirm that stopping, quitting or removing the project does not change unrelated apps' routing.
