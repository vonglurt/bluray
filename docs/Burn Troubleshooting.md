# Burn Troubleshooting: What to Do When a Disc Fails

*Paul Richeson · 31 December 2026 · written with Claude Code (Claude Fable 5.2)*

A burn can fail in four different ways on this drive, and each one calls for a different next step. This page has the decision chart, how to read the drive's own error code, the two tools that record a burn, and the record of 31 December 2026, when one disc folder failed five times and then burned.

## The short version

1. **Read the code before changing anything.** The last lines of `~/Library/Logs/DiscRecording.log` say what the drive reported.
2. **A burn that fails in the first minute has written nothing.** The disc is still blank: leave it in and try again another way.
3. **Change one thing per attempt:** the method first (folder or image), then the disc, then the speed.
4. **Keep the 5V cable in a wall charger,** not in a port on the Mac, and the data cable's USB-C end straight into the Mac.

## The decision chart

```mermaid
flowchart TD
    A([Burn failed]) --> B["Read the last lines of<br/>~/Library/Logs/DiscRecording.log<br/>or the logs/watch-*.log record"]
    B --> C{"Did the drive leave the bus?<br/>USB line says GONE, or error<br/>0x80020022 with no sense code"}
    C -- Yes --> C1["Power and cabling:<br/>USB-C end straight into the Mac,<br/>5V cable into a wall charger,<br/>4x or slower, never 6x"]
    C1 --> R([Burn again])
    C -- No --> D{"When did it fail?"}

    D -- "In the first minute:<br/>3/73/03 Power calibration area error" --> E["Nothing was written.<br/>Leave the same disc in."]
    E --> F{"Which method failed?"}
    F -- "Image (hdiutil)" --> F1["Burn the folder directly<br/>(drutil), at 1x"]
    F -- "Folder (drutil)" --> F2["Burn the folder again once.<br/>If it fails again: build the image first"]
    F1 --> G{"Burned?"}
    F2 --> G
    G -- Yes --> V
    G -- "No, same code" --> H["Try a different blank,<br/>then let the drive run 20 minutes,<br/>then a lens cleaning disc<br/>(a gentle tap on the lens is the last resort)"]
    H --> H1{"Burned?"}
    H1 -- Yes --> V
    H1 -- No --> X(["Suspect the drive:<br/>test with a DVD-R,<br/>then replace the drive"])

    D -- "Part way through:<br/>4/03/01 No write current,<br/>4/09/90 Hardware Error" --> M["The disc is spoiled.<br/>New blank, charger attached,<br/>drop to 2x or 1x,<br/>rest the drive first"]
    M --> R

    D -- "Written, then Verify failed:<br/>3/11/00 Unrecovered read error" --> N["The disc is not trustworthy.<br/>New blank, one speed slower"]
    N --> R

    R --> V{"Burn and verify<br/>finished OK?"}
    V -- Yes --> Z([Folder moves to Burned])
    V -- No --> B
```

Before any of this, the question "does it fit?" is answered by the burn's own check. `./bluray.py burn FOLDER --dry-run` prints a `Needs` line with the blocks the folder takes and a `Disc` line with the blocks free, and the burn refuses to start if the folder is larger.

## The checklist in the Archiver

When a burn fails, the Archiver opens a box by itself, **What to try next**, with the drive's own words and a checklist for the next attempt. Each step has a box to tick as it is done. The same box is at the top of the Burn sheet, where the speed and the method it suggests are already set, and a line under the disc folder in step 3 opens it again.

![The checklist after two failures](images/burn/advice-twice.png)

| Failures in a row | What the box holds |
| --- | --- |
| One | The steps for that kind of failure: for a calibration error, keep the same disc, switch method, burn at 1x |
| Two | The same, in red, and the hardware checks: the 5V cable in a wall charger, the data cable's USB-C end straight into the Mac, a different blank |
| Three or more | Also: let the drive run 20 minutes, then a lens cleaning disc |
| Five or more | Also: test with a DVD-R |

`bluray.py` works the checklist out (`burn_advice`) from three things: the drive's error code, read from the end of macOS's disc recording log; the method that failed; and how many times in a row the folder has failed, kept in `logs/failed-burns.json` until the folder burns and verifies. The Terminal window prints the same checklist under **WHAT TO TRY NEXT**.

![The Burn sheet after a failure](images/burn/burn-sheet-after-failure.png)

## Reading the error

The drive reports three numbers and a phrase. These are the ones this drive has produced.

| Code | The drive's words | When | What it means | The disc afterward |
| --- | --- | --- | --- | --- |
| `3/73/03` | Medium Error, Power calibration area error | First 10 seconds of writing, at block 512 | The drive could not set its laser power on the disc's test ring | Still blank; can be tried again |
| `4/03/01` | Hardware Error, No write current | Minutes into the burn | The laser stopped writing | Spoiled |
| `4/09/90` | Hardware Error | Minutes into the burn | The drive lost tracking and could not recover | Spoiled |
| `3/11/00` | Medium Error, Unrecovered read error | During Verify | The data was written but cannot be read back | Written but not trustworthy |
| `0x80020022`, no sense code | "Communication between the computer and the disc drive failed" | Any time | The drive left the USB bus | Blank if it happened early |

Two things about these messages are misleading:

- **macOS adds "try a different brand of disc" to `3/73/03`.** On 31 December the same disc failed with that message and burned three minutes later.
- **`drutil` exits 0 even when it prints "Burn failed".** `bluray.py` reads its words as well as its exit code, so a failed burn is never recorded as burned.

## Recording a burn

**`burnwatch.sh`** listens while a burn runs and sends the drive nothing. Run it in its own Terminal window, then burn from the Archiver as usual; stop it with Control-C. It writes `logs/watch-DATE_TIME.log`, each line stamped and tagged:

| Tag | What it follows |
| --- | --- |
| `DR` | macOS's disc recording log: start, strategy, speed and the drive's error codes |
| `KERN` | Kernel messages about the drive, its USB bridge and its hub: resets, disconnects, over-current |
| `USB` | Whether both hubs, the bridge and the drive are still on the bus, checked every 5 seconds and written when it changes |

**`./bluray.py burn FOLDER --verbose`** starts the watcher by itself, stops it when the burn ends, and adds everything the burn printed to the same record. With `--iso` it also asks `hdiutil` for its verbose output. `drutil`, which burns a folder directly, has no verbose mode; for a folder burn the watcher is the record.

```
./bluray.py burn ~/Downloads/SharedVM-2026-12-30-Part5 --speed 1 --verbose          # the folder, directly
./bluray.py burn ~/Downloads/SharedVM-2026-12-30-Part5 --speed 1 --verbose --iso    # an image built first
```

The `--verbose` switch is on the command line only; the Archiver window does not have it yet.

## USB power: what can and cannot be seen

- **macOS reports limits, not measurements.** The Mac's USB-C port offers up to 3,000 mA; each port of the unit's internal hub is rated 500 mA. There is no reading of the voltage or of the current the drive draws. An inline USB power meter is the only way to measure it.
- **The unit is USB 2.0 inside,** whatever its listing says: a USB 2.0 hub (0x214b:0x7250, two levels), an Initio USB-to-SATA bridge (0x13fd:0x0840) and a MATSHITA BD-MLT UJ240ES. It links at 480 Mb/s on every port.
- **Where the 5V cable goes matters.** Before 31 December, attaching it made the unit drop off the bus (what it was plugged into then was not recorded). Plugged into an iPhone wall charger on 31 December, the unit stayed connected through a 93-minute burn and its 70-minute verify. The listing's own advice is a separate USB port or a charger, and not a hub.
- **Use one end of the data cable.** It has a USB-C and a Type-A plug; only the USB-C end goes into the Mac.

## The record of 31 December 2026

The folder was `SharedVM-2026-12-30-Part5`: 1,272 files, 23.25 GiB. Parts 1 to 4 had burned and verified the day before on the same spindle of Verbatim BD-R discs (media ID `VERBAT IMe`).

| # | Time | Method | Speed asked, actual | Port | 5V cable | Disc | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 7:46 | Image (`hdiutil`) | 2x, 1x | First | Not attached | Not recorded | `3/73/03` at block 512 |
| 2 | 7:51 | Image | 2x, 1x | First | Not attached | Not recorded | `3/73/03` at block 512 |
| 3 | 7:56 | Image | 2x, 1x | First, after a restart at 7:54 | Not attached | Not recorded | `3/73/03` at block 512 |
| 4 | 8:14 | Image, verbose | 2x, 1x | Second | iPhone charger | Not recorded | `3/73/03` at block 512, 8 seconds into writing |
| 5 | 8:23 | Image, verbose | 2x, 1x | Second | iPhone charger | New blank | `3/73/03` at block 512, 8 seconds into writing |
| 6 | 8:28 | Folder (`drutil`) | 1x, 1x | Second | iPhone charger | Believed the same disc as 5 | Written 8:28 to 10:01; verified 10:01 to 11:11; folder moved to `Burned` |

### What was checked and ruled out

| Suspect | Finding |
| --- | --- |
| The image is too big | It needs 12,194,744 blocks; the disc has 12,219,392. It is 99.8% full, like Parts 1 to 4. The failure was at block 512, not at the end. |
| The image is damaged | Rebuilt, mounted and compared with the folder: 1,272 files and 24,967,186,702 bytes on each side, no differences in content. |
| The USB link | The drive, bridge and both hubs stayed on the bus in attempts 4 and 5, with no resets. The kernel's traffic at the failed starts matched the good start at 21:22 the night before. |
| The disc | Attempt 5 used a new blank and failed the same way. Attempt 6 then burned what is believed to be that same disc, three minutes later. |
| The port | Failed on both. |
| The 5V cable | Failed without it (1 to 3) and with it (4 and 5). |

### What was different about the attempt that worked

Paul, 31 December: "I decided to [use] `drutil burn -speed 1 -verify -eject` ... where we did not use an image. It might have something to do with the image."

Between attempt 5 and attempt 6, three minutes apart, the port, the power, the burn speed and the folder were the same, and so, as far as the record shows, was the disc. These things differed:

| | Attempts 1 to 5 | Attempt 6 |
| --- | --- | --- |
| Program | `hdiutil burn`, from an image file | `drutil burn`, from the folder |
| What is written | A UDF-only image, 12,193,516 blocks | HFS+, ISO 9660, Joliet and UDF together, as Finder writes: 12,196,844 blocks |
| Speed asked | 2 (macOS burned at 1x) | 1 (burned at 1x) |
| Time since the drive was plugged in | 1 to 23 minutes | 27 minutes |
| The lens | Untouched, as far as is recorded | Tapped by hand at some point that morning (see below) |

### The lens was tapped

Paul, 31 December, after the disc had verified: "Also, I did physically tap the lenses of the optical drive. I performed percussive maintenance, very gently. I watched the lenses bounce around after pushing at them with a tool."

The lens of an optical drive hangs on fine springs so that the drive can focus it, which is why it bounces. A lens that is stuck, or that carries a speck of dust, cannot focus the laser on the disc's test ring, and that is one way to get a power calibration error. A tap can free it or shake the dust off.

When the tap happened is not recorded. If it came between attempts 5 and 6, then two things changed before the burn that worked, the method and the lens, and the record cannot say which one mattered.

### What this does and does not show

- **Attempt 6 burned and verified:** 93 minutes of writing and 70 of verifying, both at 1x, after which the folder moved to `~/Downloads/Burned` and its entry in `logs/failed-burns.json` was cleared.
- **It shows the drive, the discs and the folder were sound,** and that a calibration failure leaves the disc usable.
- **It does not prove the image method is at fault.** The lens was also tapped that morning. The same method burned Parts 1, 3 and 4 the day before, and on 24 December an image burn succeeded after the direct method had failed twice in a row.
- **The same code has cleared by itself before.** On 23 December a direct folder burn at 2x failed with `3/73/03` at block 512 at 20:15, and the identical burn started at 20:17 succeeded.
- **The drive is marginal at writing.** On 23 and 24 December, on one cable, it also stopped part way through three burns with `No write current` and `Hardware Error`. Whether the wall charger cures that needs more burns to tell; attempt 6 is the first full burn on dual power.

So the rule the chart follows is the one the evidence supports: when calibration fails, **switch method and try the same disc again**, whichever method it was.

### Still open

- **`hdiutil` burns at 1x when asked for 2x.** Every image burn has taken about 93 minutes to write, against about 40 for a direct burn at 4x.
- **Why the image route failed five times on this morning and not the day before** is not known.
- **When the lens was tapped,** relative to the six attempts, is not recorded. The next image burn that succeeds or fails will help separate the lens from the method.

## Where the records are

| File | What it holds |
| --- | --- |
| `~/Library/Logs/DiscRecording.log` | Every burn macOS has made, with the drive's codes |
| `logs/watch-2026-12-31_081441-SharedVM-2026-12-30-Part5.log` | Attempt 4, with `hdiutil`'s verbose output |
| `logs/watch-2026-12-31_082344-SharedVM-2026-12-30-Part5.log` | Attempt 5, the same |
| `logs/failed-burns.json` | The last failure of each folder, kept until that folder burns and verifies |

The `logs/` folder is not in git: it stays on this Mac.
