# Publishing v121

1. Use a fresh extracted copy of this source package, not a working directory with a virtual environment, previous build output, or local diagnostics. Put `README.md`, `.gitignore`, and `.github/workflows/` at repository root. Review the staged filenames before pushing. Do not publish settings, device addresses, or a GitHub token.
2. Decide repository visibility and licensing. The package supplies no project license; choose one explicitly if you want to grant reuse rights. [GitHub's licensing guide](https://docs.github.com/articles/licensing-a-repository) explains the difference between public visibility and open-source licensing.
3. Run **Build Windows portable ZIP** in Actions or use `Build portable on Windows.cmd`. Confirm the portable ZIP and checksum were produced. Test the extracted EXE, not the source launcher, on Windows.
4. On a test machine, check single reconnect, two separately exposed audio links if available, both engine-restart modes, zero and restore for a known offset, and all three shortcut modes. Confirm that a paired speaker set visible as a single Windows endpoint still works through the single-device path. Do not claim hardware combinations that you did not test.
5. Open **Releases → Draft a new release**, set tag `v121`, use title **OneClick Audio Sync v121 Preview**, and mark it as a prerelease. Attach the portable ZIP and matching `.sha256` only after testing that build. GitHub's generated Source code ZIP is not the portable build. See [Managing releases](https://docs.github.com/repositories/releasing-projects-on-github/managing-releases-in-a-repository?tool=webui).

## Suggested release summary

A Windows utility by RevalWhisperer for listeners who combine laptop audio with one or more Bluetooth speakers. v121 brings single and experimental group reconnect, Voicemeeter engine restart, reversible per-output delay, and desktop shortcuts for No Delay, Added Delay, and Bluetooth + Restart. Voicemeeter routing must be configured separately. This preview does not automatically correct clock drift or verify acoustic sync.
