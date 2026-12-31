# Blu-ray Archiver

[![macOS 14 or later](https://img.shields.io/badge/macOS-14%20or%20later-3f5876)](#install)
[![Swift window, Python logic](https://img.shields.io/badge/Built%20with-SwiftUI%20%7C%20Python-3f5876)](#project-structure)
[![Burns at 4x, verified](https://img.shields.io/badge/Burns-4x%2C%20verified-1f8a4c)](#safety-rules)
[![License: MIT](https://img.shields.io/badge/License-MIT-1f8a4c)](#license)

*Split a folder into discs, burn, verify, file.* A Mac app that splits a folder into Blu-ray-sized folders, burns each one at 4x with verify, and files every verified disc's folder in `~/Downloads/Burned`. Nothing is ever deleted.

<img src="docs/images/app-main.png" width="560" alt="The Blu-ray Archiver window: the drive at the top, then 1 Preview with one disc at 96.7%, 2 Make Disc Folders, 3 Burn, and the list of verified discs.">

---

## What are you here for?

<pre>
                        +----------------------------+
                        |      * YOU ARE HERE *      |
                        |   What are you here for?   |
                        +----------------------------+
                                       |
            +--------------------------+--------------------------+
            v                          v                          v
+----------------------+   +----------------------+   +----------------------+
|   ARCHIVE A FOLDER   |   |    A BURN FAILED     |   |  SEE HOW IT IS MADE  |
|       to discs       |   |   what do I try?     |   |   design, process    |
+----------------------+   +----------------------+   +----------------------+
            |                          |                          |
   [ <a href="#install"><b>Install the app</b></a> ]        [ <a href="docs/Burn%20Troubleshooting.md"><b>Open the chart</b></a> ]       [ <a href="docs/Design%20and%20Process.md"><b>Read the design</b></a> ]
            |                          |                          |
 1. Preview                 1. Read what the drive     1. One script decides
 2. Make Disc Folders          said                    2. One window shows
 3. Burn                    2. Follow the checklist    3. Every change has
                            3. Burn again                 a picture
            v                          v                          v
  A shelf of verified        A good blank is not        The template for the
        discs                   thrown away                next decision
</pre>

**Just looking?** See the [landing page](https://vonglurt.github.io/bluray/) or the [guide](docs/Blu-ray%20Archiver%20Guide.md), which opens with Easy 1-2-3.

## Table of Contents

- [Install](#install)
- [The three steps](#the-three-steps)
- [When a burn fails](#when-a-burn-fails)
- [Safety rules](#safety-rules)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [About](#about)
- [License](#license)

---

## Install

```
git clone https://github.com/vonglurt/bluray.git
cd bluray
make open        # builds ~/Applications/Blu-ray/Blu-ray Archiver.app, installs it, opens it
```

Needs macOS 14 or later, the Command Line Tools (`swiftc`), the built-in `/usr/bin/python3`, and a Blu-ray burner for step 3. `make install` builds without opening.

It was built for one Mac and one burner. On another setup, start with **Preview**: it moves nothing.

---

## The three steps

Pick the folder to split in the **Splitting** menu at the top right, then work down the window.

1. **Preview.** One bar per disc, filled in alphabetical order to its exact burned size. Click a disc to see every file on it. Nothing moves.
2. **Make Disc Folders.** Each disc's files move into their own dated folder, `~/Downloads/NAME-YYYY-MM-DD`, then `-Part2`, `-Part3`. Folder paths are kept, and **Move Back** undoes it.
3. **Burn.** One disc at a time: write, verify, eject. A verified disc's folder moves to `~/Downloads/Burned` by itself.

<img src="docs/images/app-2-disc-list.png" width="520" alt="A disc's file list: videos with their transcripts, then a folder of pictures, each with its size.">

Two folders are built in:

- **SharedVM** (`~/Downloads/SharedVM`): a downloads folder of videos, each with its `.txt` transcript. The pair always stays on one disc.
- **Pictures** (`~/Pictures`): photos exported out of the Photos library, and screenshots. Photo libraries are never read or moved.

Any other folder can be chosen with **Other Folder…**. [The full guide](docs/Blu-ray%20Archiver%20Guide.md)

---

## When a burn fails

macOS reports a failed burn as a success. The Archiver reads what the drive itself said and opens a checklist for that kind of failure. From the second failure in a row the list grows: the charger, the cable, a different blank.

<img src="docs/images/burn/advice-twice.png" width="520" alt="The What to try next sheet after a folder failed twice: what the drive said, and a checklist of steps to tick off.">

- It tells a disc that is still blank from one that is spoiled, so a good blank is not thrown away.
- It sets the next attempt for you: the speed, and whether to burn the folder or build an image first.
- To record a burn in detail, run `./bluray.py burn FOLDER --verbose`.

[The decision chart, the drive's error codes and the record of 31 December](docs/Burn%20Troubleshooting.md)

---

## Safety rules

- Nothing moves until **Make Disc Folders** (`bluray.py stage`), and nothing is burned until **Burn**. Every move is logged in `logs/` and can be undone with **Move Back** (`unstage`).
- A file changed in the last 5 minutes, or open in another program, waits for a later disc. Spotlight and Quick Look reading a file don't count.
- Burns run at 4x and are verified. Only a verified disc's folder moves to Burned; nothing is ever deleted.
- While a disc burns, the drive is left alone: no second burn, no install.

---

## Project structure

```
bluray/
|-- bluray.py         # All the logic. Run ./bluray.py -h
|-- app/
|   |-- Sources/      # The SwiftUI window: it shows what bluray.py says
|   +-- build.sh      # Builds and installs the app (called by make install)
|-- burnwatch.sh      # Records a burn from the outside: logs, kernel, USB
|-- eject.sh          # Names what is holding a disc, then ejects it
|-- tests/            # make test: a mirror of ~/Pictures and a fake drive
|-- docs/             # The guide, the reports and their pictures
|-- index.html        # The landing page, with its pictures in site/
|-- gui/              # The five dialog-box apps of November, kept for reference
+-- logs/             # Move, burn and undo records. Not in git
```

`bluray.py` commands: `status`, `sources`, `plan`, `preview`, `drive`, `stage`, `add`, `folders`, `burn`, `unstage`.

---

## Documentation

- [Blu-ray Archiver Guide](docs/Blu-ray%20Archiver%20Guide.md): Easy 1-2-3, Pictures, Simple and Advanced.
- [Design and Process](docs/Design%20and%20Process.md): how it is put together, the seven decisions, and the template for the next one.
- [Burn Troubleshooting](docs/Burn%20Troubleshooting.md): the decision chart for a failed burn and the drive's error codes.
- [Pictures Archiving Lab Report](docs/Pictures%20Archiving%20Lab%20Report.md): the Pictures folder, the tests and the measurements.
- [SharedVM Blu-ray Lab Report](docs/SharedVM%20Blu-ray%20Lab%20Report.md): the first split, 24 November 2026.

---

## About

Made by Paul Richeson with Claude Code, to move a download folder and a pile of exported photos onto discs without losing track of one file.

---

## License

MIT License, Copyright (c) 2026 Paul Richeson. See [LICENSE](LICENSE).
