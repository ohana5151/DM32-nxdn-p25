# DM32-TEST1 — Tactical Slate (source-only customization)

Base: donttellmeimcute DM32-nxdn-p25 commit
`ec37333f34570fe66c6a3d1bc080d60f5731c3b0` (2026-12-19 release).
Target: DM-32UV with supported large color display; upstream RF hardware detection
is unchanged. The user's RF-A identification is provisional.

## What changes

An original public-safety-inspired, selectable **Tactical Slate** visual style:

- Dark blue/slate status and content panels, pale sage channel-name highlight,
  and light high-contrast text.
- Near-square large panels, with the existing signal/battery and status graphics.
- Both the full-font and compact-font screen paths get the channel highlight.
- Existing receive, scan, transmit, TX-denied, dual-watch, specialized screens
  and mode-specific data paths are reused. Specialized screens may retain the
  standard layout rather than the highlighted idle-channel panel.
- No radio protocol, RF calibration, codec, channel record, power or safety
  logic is changed. Existing saved style IDs retain their meanings; the new
  style is appended to the list. Original styles stay available. The upstream
  dark/light theme compatibility behavior for Bubble-derived styles is kept.

This is original artwork and colors, not a Motorola firmware image or an exact
reproduction of a proprietary radio interface.

## Status: not flashable

This package is modified source, not an update BIN. The matching fork source
archive includes patches but not the upstream RadioFoundry checkout, its
FreeRTOS dependency, or the C-SKY compiler/newlib. The local build environment
could not retrieve those external dependencies. The full radio image, flash/RAM
budget, stack check, simulator suite, and physical radio have not been validated.
Do not substitute a codeplug BIN for a firmware image.

## Files changed

- `tools/apply_tactical_style.py`: the fail-closed source overlay with exact
  source anchors; no protocol or hardware changes.
- `tools/build_current.py`: applies the overlay after upstream features/patches
  and before catalog and asset generation.
- `tests/test_tactical_style.py`: standalone source checks, native-host
  compilation of the added palette and panel primitive, and contrast checks.
- This README.

## Offline source checks

Run in this extracted directory with Python 3, Git and a host C compiler:

    python3 tests/test_tactical_style.py

The three tests passed on the original provided archive plus this modification.
They do not substitute for compiling the actual target firmware.

## To build and validate on a networked Linux build host

Start with a real git checkout of the pinned fork (not a ZIP nested in an
unrelated git repository), copy the four changed files to their corresponding
paths, and commit them on a new branch. This matters because the upstream
builder records the fork Git commit in the firmware and release metadata.
Build for the same profile as the installed image; do not assume it is Full.

Use the repository's own instructions, dependency pins and workflow. In
particular the builder fetches RadioFoundry commit
`e89121e97a314f0ddd0475f848713ba10710d7db` and its required submodule.
The original workflow uses an Ubuntu host and C-SKY GCC 14.3.0. The fork's
build prerequisites include the native compiler, GNU tools, and space to build
binutils/GCC/newlib.

    SOURCES_ONLY=research/toolchain sh tools/bootstrap_toolchain.sh
    sh tools/bootstrap_newlib.sh
    python3 tests/test_tactical_style.py

Choose the existing matching build profile, for example:

    python3 tools/build_current.py --jobs 4

Or, only if the current installed profile is Phase 2:

    python3 tools/build_current.py --tree build/p25-phase2 --p25-phase2 --jobs 4

Confirm the build completes without disabling features to make space. Run the
upstream host simulator and stack checks for the chosen target and review
Tactical Slate on saved channels, VFO, scan, TX denied, RX, TX, dual watch,
menu return, lock, long names, and display settings after reboot. Use the
project's documented release packaging for the matched codec-free BIN and JSON
manifest. Keep the original firmware and codeplug/calibration backup. The
existing web flasher handles the user's stock codec separately.

After a verified test image is installed, choose:
**Menu > Settings > Display > Visual style > Tactical Slate**.
For the Slate colors, choose Dark or Light under Theme. Selecting any original
style restores its original appearance.

No factory firmware, private codec or personal codeplug is redistributed.
