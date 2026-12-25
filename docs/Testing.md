# Software checks for Desktop and Core

The UCL software checks workflow runs on pushes to main and dev/native-linux and on pull requests targeting a branch with this workflow. Results include JUnit and branch coverage XML files for each desktop OS. Use standard hosted runners. Keep secrets out of checks that load pull request code.

## Desktop

Use Python 3.12 in an isolated environment. Set VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true before installing on Windows. Replace linux with win on Windows. The editable install keeps the test imports pointed at this checkout and lets setup tests inspect the firmware in the repository.

```sh
python -m pip install -e ".[linux,dev]" pytest-cov pytest-timeout hypothesis
QT_QPA_PLATFORM=offscreen python -m pytest -o addopts= -ra --timeout=90 --cov=joycon2link --cov-branch tests tools/property_reports.py
```

Check the skip reasons and OS separately. The generated cases exercise report lengths, field decoding and motor packet encoding. Coverage counts executed code and branches. It cannot demonstrate physical latency or successful Bluetooth pairing.

## Core

Run the commands in [the Core guide](../core/README.md). A standalone Core checkout can run the native tests. Use the full repo for Python codec parity. The controller stress test uses a fixed seed for reproducible packet and player assignment sequences. Clang builds exercise address and undefined behavior sanitizers. Cppcheck reviews the source. Linux and Windows development builds additionally compile the optional Qt host and an installed SDK consumer. The macOS check covers the portable code only.

## Reviews

Run the attribution checks in [AGENTS.md](../AGENTS.md). Check CodeQL for the branches covered by GitHub default setup. Dependabot alerts are separate from update PRs. CodeRabbit may require the PR author to select **Trigger review** in the bot comment. A skipped review provides no evidence of correctness. Use free reviews only. Never publish tester logs or addresses in a review.

Before release, verify sleep and wake, both hands moving independently, neutral input on link loss, motor stop, and the Steam Deck in Gaming Mode on actual hardware.
