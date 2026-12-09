# Blu-ray Archiver

Splits a folder into Blu-ray-sized dated folders, burns each one at 4x with verify, and files every verified disc folder in `~/Downloads/Burned`. Two folders are built in:

- **SharedVM** (`~/Downloads/SharedVM`): the VM's downloads, each video with its `.txt` transcript.
- **Pictures** (`~/Pictures`): photos exported out of the Photos library, and screenshots. Photo libraries are never read or moved.

A native macOS window app shows and drives one Python script, `bluray.py`, which makes every decision. Discs are filled in alphabetical order to their exact burned size, measured with `hdiutil makehybrid -print-size`.

## Install and use

```
make install     # builds ~/Applications/Blu-ray/Blu-ray Archiver.app
make open        # installs, then opens it
```

In the app: pick the folder in the **Splitting** menu (top right), then **1 Preview**, **2 Make Disc Folders**, **3 Burn**. Full instructions are in the [Blu-ray Archiver Guide](docs/Blu-ray%20Archiver%20Guide.md).

Needs macOS 14 or later, the Command Line Tools (`swiftc`), the built-in `/usr/bin/python3`, and a Blu-ray burner for step 3.

## Safety rules

- Nothing moves until **Make Disc Folders** (`bluray.py stage`), and nothing is burned until **Burn**. Every move is logged in `logs/` and can be undone with **Move Back** (`unstage`).
- A file changed in the last 5 minutes, or open in another program, waits for a later disc. Spotlight and Quick Look reading a file don't count.
- Burns run at 4x and are verified. Only a verified disc's folder moves to Burned; nothing is ever deleted.

## Layout

| Path | What it is |
| --- | --- |
| `bluray.py` | All the logic. Commands: `status`, `sources`, `plan`, `preview`, `drive`, `stage`, `add`, `folders`, `burn`, `unstage`. Run `./bluray.py -h`. |
| `app/` | The SwiftUI app (`Sources/`), built by `app/build.sh` (called by `make install`). |
| `tests/` | `make test`: 20 checks on a sparse mirror of `~/Pictures` with a fake drive. Real files and the burner are never touched. |
| `docs/` | The guide and the lab reports, with their figures (`docs/images/pictures/make_figures.py` draws the diagrams). |
| `gui/` | The five dialog-box apps of 2026-11-24, replaced by the window app and kept for reference. |
| `logs/` | Move, burn and undo records written by `bluray.py`. Not in git. |

## Documents

- [Blu-ray Archiver Guide](docs/Blu-ray%20Archiver%20Guide.md): Easy 1-2-3, Pictures, Simple and Advanced.
- [Pictures Archiving Lab Report](docs/Pictures%20Archiving%20Lab%20Report.md) (2026-12-09): the Pictures source, the tests and the measurements.
- [SharedVM Blu-ray Lab Report](docs/SharedVM%20Blu-ray%20Lab%20Report.md) (2026-11-24): the first split.

## License

MIT License, Copyright (c) 2026 Paul Richeson. See [LICENSE](LICENSE).
