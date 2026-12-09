# SharedVM Blu-ray Lab Report

2026-11-24 · Live version (editable, with comments): https://claude.ai/artifact/PxpYCApEhbU9BgbtLABNSR

Contents: [Lab report](#summary) · [Easy 1-2-3](#easy-1-2-3) · [Simple Guide](#simple-guide) · [Advanced Guide](#advanced-guide)

> **Update, 2026-12-01.** The five dialog-box apps described here have been replaced by one window app, **Blu-ray Archiver**. Folders inside SharedVM now go on the discs with their paths kept. For current instructions, see [Blu-ray Archiver Guide](Blu-ray%20Archiver%20Guide.md). This report is kept as the record of 2026-11-24. The old apps are in `~/Applications/Blu-ray/Old dialog-box apps` and still work.

## Summary

On 2026-11-24 the SharedVM download queue was split into its first Blu-ray disc folder by five new drag-and-drop Finder apps, and nothing was burned. `~/Downloads/SharedVM-2026-11-24` holds 160 videos with their transcripts (318 files, 22.04 GiB, 94.6% of a 25 GB BD-R); the other 122 videos (80.9% of a disc) wait in the queue for more downloads.

Every tool path was tested on a fake queue with real burns blocked. The first real burn at 4x is the one step not yet tried.

Three guides, quickest first: [Easy 1-2-3](#easy-1-2-3) (three steps), [Simple Guide](#simple-guide) (every app and the usual fixes), [Advanced Guide](#advanced-guide) (internals, command line, testing).

## Objective and setup

The goal was to split `~/Downloads/SharedVM` into Blu-ray-sized folders, with a procedure that runs from Finder instead of through Claude. The requirements, as asked:

- Each video moves together with its `.txt` (same name).
- Items go in alphabetical order.
- macOS GUI apps that accept drag and drop.
- A preview, as aliases, before anything moves.
- Burn speed defaults to 4x, and nothing is burned in this session.
- After a burn, the disc's files move into a Burned folder.

| Item | Value |
| --- | --- |
| Mac | macOS 26.7.3; built-in Python 3.9.6 (`/usr/bin/python3`) |
| Burner | MATSHITA BD-MLT UJ240ES over USB; macOS support level "Unsupported" |
| Disc in the drive | Blank BD-R: 12,219,392 blocks of 2 KB (23.31 GiB); write speeds 1x, 2x, 4x, 6x |
| Queue at the start | `~/Downloads/SharedVM`: 278 `.mp4` and 275 `.txt` files, 41 GB; a live QEMU VM download folder |
| Tool before this lab | `~/code/bluray/bluray.py` (status, plan, stage, burn, unstage), written 2026-11-20 |

## Method

The script was extended, wrapped in Finder apps, and both were tested without writing to the disc in the drive.

1. **Exact sizing.** `hdiutil makehybrid -print-size` gave the same size for hard links as for real copies (284,848 blocks for a five-video test set, both ways). So each disc is now measured on hard links in a hidden folder: the preview and the real split always agree, and nothing is copied.
2. **Script.** `bluray.py` gained `preview`, `add` and `folders`. `burn` now keeps the Mac awake (`caffeinate`) and moves a verified folder into `Burned`. With no blank disc inserted, discs are sized for a BD-25.
3. **Finder apps.** Five JavaScript (JXA) apps compiled with `osacompile` into `~/Applications/Blu-ray`. A compiled app registers as a drop target for any file or folder. The apps only show dialogs; the script does every check and move. A burn runs in a Terminal window so its progress shows.
4. **Script tests on a fake queue.** A scratch folder of sparse files (large size, no disk space used) held pairs, a video without a `.txt`, a `.part` download, a file with a `.temp` sibling, and a file changed seconds earlier. Discs were shrunk to 300,000 blocks (585 MiB) to force several; 7 GB sparse files then tested full-size discs.
5. **App tests without clicks.** Each app's script ran with its dialogs replaced by scripted answers. A guard let `burn` through only as a dry run; in the script-level burn test the burner command was swapped for a fake.
6. **Real run.** Plan, split off the one full disc, check that no pair was split, run the burn check as a dry run, then preview the next disc.

## Results

All 14 tests passed, and the real split produced one full disc folder with no video separated from its transcript.

| Test | Expected | Observed |
| --- | --- | --- |
| Plan a fake queue at 300,000 blocks a disc | Alphabetical, pairs together, case ignored | 3 discs: 92.4% and 77.0% full, 61.7% partial; alpha, Bravo, charlie… in order |
| Unfinished downloads | Held back | `.temp` sibling and just-changed file listed as not ready; stray `.part` flagged |
| Preview | Aliases per disc, nothing moved | 3 disc folders + "Not ready" folder of aliases, `Summary.txt` |
| Make folders (stage) | Full discs only | 2 folders made, partial disc left in the queue, old preview removed |
| Add a video through a preview alias | Its `.txt` comes along | `.mp4` and `.txt` both moved |
| Add a video that doesn't fit | Refused, file stays | "doesn't fit, left where it was" |
| Real file dragged into the preview | Preview won't rebuild over it | Refused, file named |
| Undo on the preview or a burned folder | Refused | Both refused |
| Burn check on the preview or the queue | Refused | "holds aliases" / "live download folder" |
| Burn with the burner faked | 4x, verify, eject, then Burned | `caffeinate -ims drutil burn -speed 4 -verify -eject`; folder moved to `Burned` |
| Next folder name after a burn | Skips names in Burned | Burned name not reused |
| Burn from the app (real burn blocked) | Terminal launcher at the chosen speed | Launch caught at 4x, and at 2x via Other Speed… |
| All five apps, double-click and drop | Dialogs, choices, Finder reveal | Every flow ran; wrong drops explained, nothing moved |
| Nothing fills a disc yet | Exit code 2, message shown in the app | Both |

| Real run, SharedVM | Value |
| --- | --- |
| Ready when planned | 282 items, 561 files, 40.88 GiB; planning took 1.3 s |
| Disc 1: `SharedVM-2026-11-24` | 160 items, 318 files, 22.04 GiB, 11,556,372 blocks = 94.6% of the disc |
| Why not 100% | The next video is 1.30 GiB; only 1.25 GiB was left, and items are never skipped |
| Pairs split between disc and queue | None |
| Burn check (dry run) | Passes against the blank BD-R |
| Left in the queue | 122 items, 243 files, 18.84 GiB = 80.9% of a disc; 3 still downloading |
| Move log | `~/code/bluray/logs/2026-11-24_154712-stage.tsv` |

## Findings and open items

The split follows every rule asked for, and the apps work end to end up to the burn itself.

- **Exact sizing is cheap.** Measuring discs on hard links planned the real 41 GB queue in 1.3 s, and the preview matches the real split exactly.
- **The no-skipping rule costs at most one video per disc.** Disc 1 left 1.25 GiB unused because the next video was 1.30 GiB.
- **A live queue reorders a little.** A video that finishes downloading after its disc was made goes on a later disc, even if its name sorts earlier. Three items were in that state at the split.

- [ ] First real burn: drop `SharedVM-2026-11-24` on **3 Burn Disc**. `drutil burn -speed 4` hasn't been tried on this drive yet; a full disc should take about 50 minutes to write and verify. If it takes far longer or shorter, the speed setting isn't taking.
- [ ] Watch the dialogs on screen during the first run of each app; the tests used scripted clicks.
- [ ] Click **Allow** when each app, and Terminal on the first burn, asks for access to Downloads.
- [ ] Disc 2 (`SharedVM-2026-11-24-Part2` or a later date) waits until the queue fills a disc; **Include Partial Disc** makes it early.

---

# Easy 1-2-3

Three steps take the SharedVM downloads to a finished disc. The apps are in `~/Applications/Blu-ray`.

1. **Make the disc folder.** Double-click **2 Make Disc Folders**, then click **Make 1 Full Disc**. A folder such as `SharedVM-2026-11-24` appears in Downloads.
2. **Burn it.** Put a blank BD-R in the drive. Drag that folder onto **3 Burn Disc**, then click **Burn at 4x**.
3. **Label it.** When the notification says the disc is burned and verified (about 50 minutes), write the folder name on the disc. The folder is now in `Downloads/Burned`.

First time only: click **Allow** when an app asks to use the Downloads folder. If step 1 says nothing fills a disc yet, wait for more downloads and try again.

---

# Simple Guide

## The apps

Five apps in `~/Applications/Blu-ray` do the whole job; each works by double-clicking it or by dragging things onto its icon. A `Read Me.txt` beside them repeats this guide.

| App | Double-click | Drag onto it | Moves files? |
| --- | --- | --- | --- |
| **1 Preview Discs** | Opens `Downloads/Blu-ray Preview`: one folder of aliases per disc | A folder to preview instead of SharedVM | No |
| **2 Make Disc Folders** | Shows the plan, then moves files into the disc folders | A folder to split instead of SharedVM | Yes |
| **3 Burn Disc** | Pick a disc folder to burn | A disc folder to burn | Burns, then moves the folder to Burned |
| **Add to Disc** | Choose videos | Videos, or aliases from the preview | Yes, only if they fit |
| **Undo Disc Folder** | Pick a disc folder | A disc folder not yet burned | Yes, back to SharedVM |

Tip: Cmd-drag the apps into a Finder window's toolbar or the Dock, so you can drop folders on them from anywhere.

## Step by step

Steps 1 and 3 are optional; 2, 4 and 5 make a disc.

1. **Preview.** Double-click **1 Preview Discs**. Finder opens `Downloads/Blu-ray Preview` with a folder per disc, named with its fill, such as "Disc 1 - SharedVM-2026-11-24 (95% full)". Select an alias and press Space to play it. `Summary.txt` lists every disc for printing. Nothing moves, and the preview is rebuilt each time.
2. **Make disc folders.** Double-click **2 Make Disc Folders**. Read the plan, then click:
    - **Make N Full Discs** to leave a part-full last disc in SharedVM until more downloads arrive, or
    - **Include Partial Disc** to make that folder now too.
3. **Adjust, if needed.** Drag videos onto **Add to Disc** and pick a folder; each video's `.txt` comes along, and anything that won't fit stays where it was. Drag a disc folder onto **Undo Disc Folder** to put its files back in SharedVM.
4. **Burn.** Insert a blank BD-R; if macOS asks what to do with it, click **Ignore**. Drag a disc folder onto **3 Burn Disc**. It checks the disc and the fit, then asks **Burn at 4x?** (**Other Speed…** picks another). A Terminal window shows the write, the verify and the eject.
5. **Finish.** Wait for the "burned, verified" notification, about 50 minutes for a full disc. Don't use the drive until then. The folder has moved to `Downloads/Burned`; write its name on the disc.

Burned with Finder instead (right-click the folder, **Burn**, Burn Speed 4x)? Drag the folder into `Downloads/Burned` yourself afterwards.

## Rules and first-run setup

The apps decide what goes on each disc by these rules, so there is nothing to choose by hand.

- Videos go alphabetically, ignoring upper and lower case.
- A video and its `.txt` (same name) always move together.
- A disc is filled until the next video won't fit; videos are never skipped, so the next disc starts where this one ended.
- Disc size comes from the blank disc in the drive, or a 25 GB BD-R if none is inserted.
- Videos the VM is still downloading stay in SharedVM for a later disc.
- Disc folders are `Downloads/SharedVM-YYYY-MM-DD`, then `-Part2`, `-Part3` the same day.
- Burn speed is 4x unless you pick another.
- Nothing is ever deleted; every move is logged in `~/code/bluray/logs`.

The first time each app runs, macOS asks to let it use the Downloads folder: click **Allow**. Terminal may ask the same on the first burn.

## If something goes wrong

Every message below leaves your files safe; the worst case is one spoiled blank disc.

| Message | What it means | Do this |
| --- | --- | --- |
| "Nothing staged: the ready files fill only N% of a disc" | Not enough finished downloads for a full disc | Wait for more, or click **Include Partial Disc** |
| "the disc in the drive is not blank" | No disc, a used disc, or the drive is busy | Insert a blank BD-R, drop the folder again |
| "no burner found" | The USB drive isn't connected | Plug it in, wait a few seconds, try again |
| "holds aliases instead of real files" | A preview folder was dropped on Burn Disc | Drop the real disc folder from Downloads |
| "this is the live download folder" | SharedVM itself was dropped on Burn Disc | Make disc folders first |
| "doesn't fit, left where it was" | The chosen disc folder has no room | Drop it again and pick **New disc folder** |
| "holds real files, not just aliases" | A real file was dragged into the preview | Move it back to SharedVM, then preview again |
| "is already burned" | Undo was asked for a folder in Burned | Nothing to undo |
| "burn FAILED" notification | That BD-R is spoiled; the folder is untouched | Burn the same folder to a new disc; pick 2x if it fails again |
| An app can't read Downloads | Access was denied once | System Settings > Privacy & Security > Files and Folders: turn the app on |

---

# Advanced Guide

## How it fits together

![The apps only ask; bluray.py does every check and move](bluray-architecture.png)

The apps only ask questions and show results; `bluray.py` does every check and move, calling `lsof`, `hdiutil`, `drutil` and `caffeinate`. Files only ever travel SharedVM → disc folder → Burned, or back to SharedVM through Undo; the preview holds aliases and moves nothing.

## Command line

Every app action is one `~/code/bluray/bluray.py` command, so anything the apps do can be run or scripted from Terminal. It needs only macOS's Python 3 and built-in tools (`drutil`, `hdiutil`, `lsof`, `caffeinate`).

| Command | What it does | Changes anything? |
| --- | --- | --- |
| `status` | Drive, disc, queue, waiting items, disc folders, Burned count | No |
| `plan` | The discs `stage` would make, at exact size | No |
| `preview` | Builds `Blu-ray Preview`: aliases per disc + `Summary.txt` | No files moved |
| `stage [--include-partial] [--max-parts N]` | Moves files into disc folders, full discs only by default | Moves files |
| `add FILE… [--to FOLDER]` | Moves files and their same-name partners into a disc folder (new by default), only what fits | Moves files |
| `folders` | Disc folders waiting to be burned, with % of disc | No |
| `burn FOLDER` | Checks, burns at 4x, verifies, ejects, moves the folder to `Burned` | Writes the disc |
| `unstage FOLDER [--force]` | Moves a disc folder's files back to the queue | Moves files |

| Option | Default | Use |
| --- | --- | --- |
| `--queue` | `~/Downloads/SharedVM`, or `$BLURAY_QUEUE` | Folder to take files from |
| `--dest` | `~/Downloads`, or `$BLURAY_DEST` | Where disc folders, `Burned` and the preview go |
| `--prefix`, `--date` | `SharedVM`, today | Disc folder naming |
| `--media bd25\|bd50\|bd100\|bd128`, `--blocks N` | Blank disc in the drive, else `bd25` | Disc size |
| `--margin-mb` | 16 | Space kept free per disc |
| `--settle` | 5 minutes | How long a file must be unchanged to count as finished |
| `--json` | Off | Machine-readable output; its `text` field is what the apps display |
| `burn --speed` | 4 | Burn speed (the drive offers 1, 2, 4, 6) |
| `burn --dry-run`, `-y` | Off | Checks only / skip the confirmation |
| `burn --terminal` | Off | Run the burn in a new Terminal window (what Burn Disc does) |
| `burn --no-move` | Off | Leave the folder in place after a good burn |
| `burn --iso` | Off | Burn through a temporary UDF image instead of the folder |

Exit codes: `stage` returns 2 when nothing fills a disc yet; `burn` returns non-zero when the burn or verify fails. Error text goes to stderr, which is what the apps show in their dialogs.

## How discs are sized

Each disc is measured at the exact size macOS will burn, so a folder that passes planning always fits its disc.

1. **Scan.** Finished files are grouped by name without extension (video + `.txt` = one item) and sorted ignoring case. An item waits if a file is open by any process (`lsof`), has a `.part` or `.temp` sibling, or changed within `--settle` minutes.
2. **Estimate.** Each file's size rounded up to 2 KB blocks, plus 2 blocks per file and 2,048 blocks for the filesystem. Items are taken while the estimate fits the capacity minus the margin.
3. **Measure.** Those files are hard-linked into a hidden `~/Downloads/.bluray-sizing-<pid>` folder and sized with `hdiutil makehybrid -print-size`: the HFS+, ISO 9660, Joliet and UDF layout that Finder and `drutil` write. A hard link is a second name for the same data, so nothing is copied, and the size matches the real folder's (284,848 blocks both ways in the test).
4. **Trim or top up.** Items come off the end while the disc is over; the next ones go on, one at a time, while it is still under. The first item that doesn't fit closes the disc.
5. **Repeat.** The next disc starts with that item. Only the last disc can be partial; an item larger than a whole disc is reported and left out.

Capacity is the blank disc's free blocks (12,219,392 for a 25 GB BD-R), or `--media` / `--blocks`, minus a 16 MB margin (8,192 blocks). `stage` measures each folder again after moving into it. The sizing folder is removed after every run; leftovers from a crashed run are cleared next time, deleting only names whose data still exists elsewhere.

## Safety rules and recovery

The tools only move files, never delete them, and each command refuses the mistakes listed here.

| Command | Refuses or protects against |
| --- | --- |
| Every move | Overwriting: a name already at the destination stops the run, keeping the log so far |
| `preview` | Rebuilding over real files: the preview may hold only aliases, `Summary.txt` and its own folders |
| `burn` | A folder of aliases, an empty folder, the queue itself, no burner, a disc that isn't blank, a folder larger than the disc's free space |
| `burn` | Sleep mid-burn (`caffeinate -ims`); a failed burn leaves the folder in place, only a verified one moves to `Burned` |
| `add` | `Burned`, the preview or the queue as a target; items still downloading; names already in the target |
| `unstage` | The preview, the queue, and folders in `Burned` (unless `--force`); names already in the queue are kept back |
| New folder names | Reusing a name that is already in `Burned` |

Every move is logged as `source` tab `destination` lines in `~/code/bluray/logs/<date>_<time>-<action>.tsv` (actions: stage, add, unstage, burned). To undo a stage, drop the folder on **Undo Disc Folder**, or move each destination back to its source from the log.

## Changing and testing the apps

Change rules and checks in `bluray.py`, and only wording or buttons in the app scripts, then rebuild.

| File | Role |
| --- | --- |
| `~/code/bluray/bluray.py` | Every rule, check and move |
| `~/code/bluray/gui/common.js` | Shared app code: runs the script, shows dialogs, handles double-click (`run`) and drops (`openDocuments`) |
| `gui/preview.js`, `make.js`, `burn.js`, `add.js`, `undo.js` | One per app: its dialogs and buttons |
| `gui/build-apps.sh` | Compiles the apps into `~/Applications/Blu-ray` (or a folder you name), sets the two burn icons, copies `Read Me.txt` |
| `gui/Read Me.txt` | The guide that sits beside the apps |
| `~/code/bluray/logs/` | Move logs; a burn's one-off Terminal launcher sits here until it runs |

Rebuild after any edit with `~/code/bluray/gui/build-apps.sh`. macOS treats a rebuilt app as new, so it asks for Downloads access again.

To test without touching SharedVM or the disc:

1. Make a scratch queue of sparse files: `mkfile -n 7g name.mp4` sizes as 7 GB but uses no disk space. `touch -t` an old date so the files count as finished.
2. Point the tools at it with `BLURAY_QUEUE=<scratch>/SharedVM` and `BLURAY_DEST=<scratch>`; the apps' shell calls inherit both.
3. Add `--blocks 300000` to get several small discs from small files.
4. For an app, run `common.js` + its `.js` + a stub file through `osascript -l JavaScript`. Later function declarations win, so the stub replaces `ask`, `tell`, `pick` and `runTool` with scripted answers.
5. In that stub, let `burn` through only with `--dry-run`, which reads the drive's status but never writes.
