# Blu-ray Archiver Guide

2026-12-01, updated 2026-12-09 · For the **Blu-ray Archiver** app in `~/Applications/Blu-ray`. It replaces the five dialog-box apps from 2026-11-24 with one window. Since 2026-12-09 it also archives **`~/Pictures`** (exports and screenshots, never the Photos library): see [Pictures](#pictures) and the [Pictures Archiving Lab Report](Pictures%20Archiving%20Lab%20Report.md).

Contents: [Easy 1-2-3](#easy-1-2-3) · [Pictures](#pictures) · [Simple Guide](#simple-guide) · [Advanced Guide](#advanced-guide)

![The Blu-ray Archiver window, with discs burning](images/app-5-burning.png)

---

# Easy 1-2-3

Open **Blu-ray Archiver** (Spotlight: type `Blu-ray Archiver`, or Finder > Go > Home > Applications > Blu-ray). The window shows the three steps top to bottom.

1. **Preview.** Wait for the disc bars to appear (about 2 minutes for 30,000 files). Each bar is one disc. Click a disc to see what's on it.
2. **Make Disc Folders.** Click **Make N Disc Folders**, then confirm. The files move out of SharedVM into `~/Downloads/SharedVM-YYYY-MM-DD`, `-Part2`, … Nothing is burned.
3. **Burn.** Put a blank BD-R in the drive. Click **Burn…** next to the first folder, check the green ticks, then click **Burn at 4x**. When the notification says it is burned and verified, label the disc with the folder name and do the next one.

That's all. The folder of each verified disc moves to `~/Downloads/Burned` by itself.

---

# Pictures

The same three steps work for `~/Pictures`, for photos kept as exported folders instead of in the Photos library.

1. **Choose Pictures.** Click the folder name at the top right (*Splitting*) and pick **Pictures**, or File › Split Pictures. When SharedVM has no full disc, step 1 offers **Split Pictures** by itself, with its size.
2. **Preview, Make, Burn** exactly as above. Disc folders are named `Pictures-YYYY-MM-DD`, `-Part2` …, and a verified one moves to `~/Downloads/Burned` like the others.
3. To go back, pick **SharedVM** in the same menu. When Pictures has nothing left to fill a disc, its empty screen offers **Split SharedVM**.

What happens to Pictures:

- **The Photos library is never read, split or moved** (nor any other photo library: Photo Booth, iPhoto, Aperture). Step 1 says *Left alone: Photos Library.photoslibrary*.
- Everything else goes on the discs: exported folders, `Screenshots`, and new screenshots, which this Mac saves loose in `~/Pictures`. A photo stays on the same disc as its raw file and sidecars (same name: `P1154234.JPG` + `.RW2`, `IMG_3889.HEIC` + `.MOV` + `.xmp`).
- A file changed in the last 5 minutes waits for a later disc, so a screenshot you just took, or an export still copying in, is never cut off. While an export runs, step 1 shows *… and N more items not finished yet*: let it finish, then click **Check Again**.
- **Folders left empty go too.** When Make Disc Folders takes the last file out of an export folder, the folder is removed from Pictures, so the exports leave Pictures as they go to disc. A folder only partly on this disc stays until the next. (If you ever save screenshots into a folder inside Pictures, that one folder is kept.) **Move Back** puts the files and their folders back.

![SharedVM with only part of a disc: Pictures is suggested](images/pictures/app-1-suggest-pictures.png)

---

# Simple Guide

## The window

![Before anything moves: the plan, the Make button, and the burned list](images/app-1-preview.png)

| Part | What it shows | What you can do |
| --- | --- | --- |
| Top bar | The drive: **Blank BD-R in the drive** (green), no disc / not blank (orange), no burner (red), or **Burning …** (blue). On the right: the folder being split. | Click the folder name for a menu: **SharedVM**, **Pictures** (each with its size), or **Other Folder…**. Click ↻ to check everything again (⌘R). |
| 1 Preview | One bar per disc, filled to its exact size, in alphabetical order. A part-full last disc is orange. Files not finished yet are listed under the discs (three, then a count). When there is no full disc, the other folder is suggested. | Click a disc for its file list. **Show as Aliases in Finder** makes the old `Blu-ray Preview` folder of aliases. **Check Again** re-measures. |
| 2 Make Disc Folders | Which folders will be made. | **Make N Disc Folders**. Tick **Also make the partial disc** to include the orange one. |
| 3 Burn | The disc folders waiting to be burned, each with its fill. | **Burn…** on a folder. **⋯** for Show in Finder, Add Files…, Move Back to SharedVM. Drop files on a folder (or on the dashed box) to add them. |
| Burned | Verified discs, newest first. | 🔍 shows a burned folder in Finder. |

A green, orange or red bar at the top of the page reports how the last action went. Click **Details** to see the full report, or **Show in Finder** to see the folders it made.

## Step by step

**1. Preview.** The app measures every disc the way macOS writes it, so a disc never comes out too full. Click a disc to list every video, picture and folder on it, with sizes. Double-click a row to show that file in Finder. Nothing moves in this step.

![What's on disc 2](images/app-2-disc-list.png)

**2. Make Disc Folders.** Click the button and confirm. The bottom bar shows the progress. When it finishes, the new folders appear in step 3 and the preview shows only what's left. Leave a part-full last disc in SharedVM until more downloads arrive, unless you tick **Also make the partial disc**.

![After Make Disc Folders](images/app-3-disc-folders.png)

**3. Burn, one disc at a time.**

1. Insert a blank BD-R. If macOS asks what to do with it, click **Ignore**. The top bar turns green.
2. Click **Burn…** next to the folder. The sheet checks the drive, the disc and the fit.
3. Keep the speed at **4x** (the default) and click **Burn at 4x**.

   ![The burn sheet](images/app-4-burn-sheet.png)

4. A Terminal window opens and writes, verifies and ejects the disc. A full disc takes about 45 minutes. The folder's row shows the time so far. The other Burn buttons wait, because there is only one drive.
5. A notification says *burned, verified and moved to Burned*. The folder moves to **Burned**. Label the disc with the folder name.

You can quit the app while a disc burns: the burn runs in Terminal. When you reopen the app, it shows the burn again.

## Adjusting a disc by hand

- **Add files:** drag videos or folders from Finder (or aliases from the preview) onto a disc folder in step 3, then click **Add**. Each video's `.txt` comes with it. Anything that doesn't fit stays where it is, and the report says so.
- **Start a disc by hand:** drop files on the dashed box under the folders, or click **Choose…**.
- **Undo a disc folder:** **⋯ › Move Back to SharedVM…** puts every file back where it came from and removes the empty folder. Burned folders can't be moved back.

## The rules the app follows

- Files go in alphabetical order of their path, ignoring upper and lower case.
- A video and its `.txt` (same name, same folder) always go on the same disc.
- **Folders inside SharedVM go on the discs with their paths kept**, including hidden files and empty folders inside them. A folder too big for one disc continues on the next disc under the same path. Locked files stay locked.
- The top-level folders (`Pictures`, `Screenshots`, `Desktop Junk` …) stay in SharedVM even when emptied, so new files have somewhere to go. An empty top-level folder is never put on a disc. (In `~/Pictures` it is the other way round: emptied folders are removed. See [Pictures](#pictures).)
- A disc is filled until the next item won't fit, sized for the blank disc in the drive (a 25 GB BD-R if none is inserted).
- Files the VM is still downloading, open in another program, or changed in the last 5 minutes wait for a later disc. Spotlight and Quick Look reading a file don't count; anything writing it does.
- Disc folders are named after the folder being split: `SharedVM-YYYY-MM-DD` or `Pictures-YYYY-MM-DD`, then `-Part2`, `-Part3` on the same day.
- Step 3 lists the disc folders of the folder being split. A Pictures disc folder can only be moved back into Pictures.
- Nothing is ever deleted. Every move is logged in `~/code/bluray/logs` (File › Show Move Logs).

## The first time

macOS asks whether **Blu-ray Archiver** may use the Downloads folder. Click **Allow**. The burn's Terminal window may ask once too.

## If something goes wrong

| You see | Do this |
| --- | --- |
| Top bar: **No disc in the drive** or **isn't blank** | Insert a blank BD-R. The bar updates within about 10 seconds. |
| Burn sheet: red ✗ lines | Fix what they say, then click **Check Again**. |
| A disc folder's bar is red: **Too big for the disc** | You added files by hand. Use **⋯ › Move Back** and make the folder again, or move a few files out in Finder. |
| Notification: **burn FAILED** | The folder stays in step 3, and the app opens **What to try next**: a checklist for the next attempt, longer from the second failure in a row. Tick the steps, then click **Burn Again…**; the speed and method it suggests are already set. The chart behind it is in [Burn Troubleshooting](Burn%20Troubleshooting.md). |
| A file you expected is listed as **still downloading** | Wait until the VM finishes it, then click **Check Again**. |
| The preview seems out of date | Click **Check Again** (⌘R). |
| The app says it can't read Downloads | System Settings › Privacy & Security › Files and Folders › Blu-ray Archiver › Downloads: on. |

---

# Advanced Guide

## How it fits together

```
Blu-ray Archiver.app  (SwiftUI window, ~/code/bluray/app)
      │  runs /usr/bin/python3 ~/code/bluray/bluray.py <command> --json
      │  reads "@progress …" lines from stderr while it works
      ▼
bluray.py  (all checking, sizing and moving; the same rules as before)
      ├─ drutil list/status   drive and blank disc        (never while a burn runs)
      ├─ hdiutil makehybrid -print-size   exact disc size of hard-linked items
      ├─ lsof                 files still open
      └─ Terminal: bluray.py burn … → caffeinate drutil burn -speed 4 -verify -eject → Burned/
```

The app holds no rules of its own. Every button is one `bluray.py` command:

| In the app | Command |
| --- | --- |
| Top bar (every 8 s while the app is in front, or while burning) | `drive --json` |
| *Splitting* menu sizes, the suggestion on an empty screen | `sources --json` |
| Splitting Pictures (or another folder) | every command below with `--queue ~/Pictures` |
| Step 3 and Burned lists | `folders --json` |
| 1 Preview | `plan --json --items` |
| Show as Aliases in Finder | `preview --json` |
| Make Disc Folders | `stage --json [--include-partial]` |
| Burn… (the checks) | `burn FOLDER --dry-run --json` |
| Burn at 4x | `burn FOLDER --speed 4 --terminal` |
| Drop files / Add Files… | `add PATH… [--to FOLDER] --json` |
| Move Back | `unstage FOLDER` |

Only one action that moves files runs at a time. Starting one stops a preview that is still measuring. Burning runs alongside, because it moves nothing until the disc has verified.

## Burns in progress

`bluray.py` finds running burns from the process list (`ps`), looking for `bluray.py burn FOLDER --speed N`. While one runs:

- `drive`, `folders`, `plan` and `add` don't query the drive at all, and size discs as a 25 GB BD-R.
- `burn --dry-run` reports *the drive is busy burning …*, so no second burn can start, from the app or from the old apps.
- The app shows the burning folder with its elapsed time against an estimate of 2 × size ÷ (4.5 MB/s × speed), the time to write and verify.

A burn started from the old **3 Burn Disc** app or from the command line shows up the same way.

## Command line

Everything the app does also works in Terminal:

```
~/code/bluray/bluray.py status            # drive, disc, queue and disc folders (read-only)
~/code/bluray/bluray.py drive             # quick: the drive, or the burn that is running
~/code/bluray/bluray.py plan              # what stage would move (read-only)
~/code/bluray/bluray.py sources           # quick: what SharedVM and Pictures hold
~/code/bluray/bluray.py plan --queue ~/Pictures    # the same for Pictures; any command takes --queue
~/code/bluray/bluray.py stage             # make the full disc folders
~/code/bluray/bluray.py burn ~/Downloads/SharedVM-2026-12-01-Part2   # asks first; 4x, verify, eject, Burned/
~/code/bluray/bluray.py unstage ~/Downloads/SharedVM-2026-12-01-Part2
```

Run any command with `-h` for its options (`--media bd50`, `--settle`, `--margin-mb`, `--include-partial` …).

To record a burn, add `--verbose` to `burn`, or run `~/code/bluray/burnwatch.sh` in its own Terminal window while burning from the app. Both write `logs/watch-*.log`; see [Burn Troubleshooting](Burn%20Troubleshooting.md).

| Variable | Effect |
| --- | --- |
| `BLURAY_QUEUE`, `BLURAY_DEST` | The folder to split and where disc folders go (defaults `~/Downloads/SharedVM`, `~/Downloads`). |
| `BLURAY_PICTURES`, `BLURAY_SCREENSHOTS` | The Pictures folder the app offers (default `~/Pictures`) and where screenshots are saved (default: what macOS says). For tests. |
| `BLURAY_LOGS` | Where move logs go (default `~/code/bluray/logs`). |
| `BLURAY_PROGRESS=1` | Print `@progress …` status lines on stderr (the app sets it). |
| `BLURAY_FAKE_DRIVE='{json}'`, `BLURAY_FAKE_BURNS='[json]'` | Tests: a made-up drive and burn list. The real drive and process list are never consulted. |

## Building the app

```
cd ~/code/bluray && make install   # → ~/Applications/Blu-ray/Blu-ray Archiver.app (or: app/build.sh)
cd ~/code/bluray && make test      # the Pictures tests; make open installs and opens the app
```

It compiles `app/Sources/*.swift` with the Command Line Tools' `swiftc` (no Xcode needed), writes the path of `bluray.py` into the app's Info.plist, uses the system's burning icon, and signs ad hoc. After a rebuild, macOS asks once more for Downloads access.

| File | Contents |
| --- | --- |
| `app/Sources/Tool.swift` | Runs `bluray.py`, reads its JSON and progress lines; size formatting |
| `app/Sources/Model.swift` | The window's state and its actions (one `bluray.py` command each) |
| `app/Sources/Views.swift` | The main window: top bar, the three steps, Burned |
| `app/Sources/Sheets.swift` | The Burn sheet and the disc file list |
| `app/Sources/App.swift` | App entry, menus |
| `app/Sources/Snapshot.swift` | Test mode (below) |

## Testing without touching real files or the drive

The app has a test mode that runs the same code as the window, without showing it, and saves PNGs of the views. The pictures in this guide came from it, using a demo queue of sparse files (big on paper, no disk space):

```
export BLURAY_QUEUE=/tmp/demo/SharedVM BLURAY_DEST=/tmp/demo BLURAY_LOGS=/tmp/demo/logs
export BLURAY_FAKE_DRIVE='{"present":true,"name":"Test","media":"BD-R","blank":true,"free_blocks":12219392,"speeds":"2x, 4x"}'
export BLURAY_SNAPSHOT=/tmp/shots BLURAY_SNAPSHOT_STEPS="load,shot:main,detail:0:disc,make,shot:made,burnsheet:0:burn,dump"
~/Applications/Blu-ray/"Blu-ray Archiver.app"/Contents/MacOS/"Blu-ray Archiver"
```

The steps are `load`, `shot:NAME[:WxH]`, `detail:I:NAME`, `burnsheet:I:NAME`, `make`, `make-partial`, `add:I|new:PATH`, `moveback:I`, `fakeburn:I:SECONDS` (pictures only) and `dump` (prints the state). `burnstart:I` is refused unless `BLURAY_TOOL` points at a mock burner, so a test can never burn a disc.

Tested on 2026-12-01 with a demo queue: plan, disc list, Make (full and partial), Add to a full folder (refused, files stay) and to a new folder, Move Back (three times in a row), the burn checks, and starting a burn through a mock burner. All of it ran with a fake drive while a real disc was burning, and the real drive and Downloads were not touched.

### Pictures tests

```
python3 -I ~/code/bluray/tests/test_pictures.py     # 20 checks, about a minute
```

It builds a sparse mirror of your real `~/Pictures` (same names, sizes and dates, no data, no disk space) in a temporary folder, with an unreadable stand-in Photos library and a fake drive, and runs the whole Pictures path on it: estimate, plan, the open-file rule, Make, Move Back, the guard against moving a disc folder into the wrong source, screenshots, SharedVM's unchanged rules, and a burn through a fake `drutil` into Burned. The real Pictures is only read. It deletes its temporary folder when everything passes. Results from 2026-12-09 are in the [lab report](Pictures%20Archiving%20Lab%20Report.md#iv-test-data-and-simulations).

## The old dialog-box apps

They are in `~/Applications/Blu-ray/Old dialog-box apps` and still work: they run the same `bluray.py`. Rebuild them with `~/code/bluray/gui/build-apps.sh`. Delete the folder once you don't need them.

## Changes on 2026-12-09

- New source: **`~/Pictures`** (header menu, File › Split Pictures, and a suggestion when the folder being split has no full disc). Photo libraries are skipped whole; emptied export folders are removed; disc folders are named `Pictures-YYYY-MM-DD`.
- `bluray.py`: `sources` command; `--prefix` defaults to the folder's name; `unstage` refuses the wrong source; libraries reported as *Left alone*.
- Fixed: Spotlight indexing new files made them look "open", so the plan changed from run to run. Reads by macOS's indexers no longer hold a file back; writes still do.
- Step 1 shows at most three "not finished yet" lines, then a count.
- `make install`, `make open` and `make test` (a new `Makefile`). The project is in git, in the private GitHub repository `vonglurt/bluray`; `logs/` stays out of it.

## Changes on 2026-12-01

- New: **Blu-ray Archiver**, one window instead of five dialog-box apps.
- `bluray.py`: the `drive` command; `plan --items`; progress lines; burns detected from the process list, with the drive left alone during a burn; a second burn refused while one runs; `BLURAY_LOGS`, `BLURAY_FAKE_DRIVE`, `BLURAY_FAKE_BURNS`.
- Fixed: after Make Disc Folders, emptied top-level folders such as `Pictures` were planned as items of their own (shown first as "still downloading", then moved onto the next disc). They now stay in SharedVM.
- Subfolders go on the discs with their paths kept (since earlier on 2026-12-01).
