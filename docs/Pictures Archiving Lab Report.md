# Pictures to Blu-ray: Exports In, Library Out, Screenshots Along

*Paul Richeson · Lab Report — IEEE Format · 9 December 2026*

**Paul Richeson**: producer, animator, writer, coder, implementer, developer, founder · **Claude Code** (Claude Opus 5.5): team pair · MIT License, Copyright (c) 2026 Paul Richeson

**Companions:** [Blu-ray Archiver Guide](Blu-ray%20Archiver%20Guide.md) (how to use it) · [SharedVM Blu-ray Lab Report](SharedVM%20Blu-ray%20Lab%20Report.md) (2026-11-24, the first split) · `bluray.py` · `app/Sources/` · `tests/test_pictures.py` · `docs/images/pictures/make_figures.py` (draws every figure here)

<img src="images/pictures/seal.svg" width="120" alt="Von Glurt Approved seal">

**Von Glurt Approved**

**TL;DR.** Blu-ray Archiver now splits `~/Pictures` as well as SharedVM: exported folders and screenshots go onto dated discs and then into Burned, and the Photos library is never touched. At 11:27 `~/Pictures` held one full BD-25 (99.7%) and half of another; an export running during the lab grew it to three full discs and most of a fourth.

**Question.** Can the files kept outside the Photos library in `~/Pictures` (exports and screenshots) fill a Blu-ray and go through the same stage, burn and Burned steps as SharedVM, without touching the library?

**Summary.** Yes. At 11:27 on 9 December 2026, `~/Pictures` held 2,506 finished files (35.18 GiB) outside `Photos Library.photoslibrary`. Measured exactly as macOS burns them, they make **Pictures-2026-12-09**, 612 items, 1,189 files, 23.22 GiB, **99.7%** of a BD-25 (the first part of the 2024-04-24 camera import), and **Pictures-2026-12-09-Part2**, 1,142 items, 11.95 GiB, **51.3%** (the rest of the camera import, iphoneNovember2026, Saved and Screenshots). The quick estimate shown on the empty screen said "about 1.5 discs" (1.51); the exact plan gives 1.513. Twenty regression tests pass on a sparse mirror of the real folder. The work turned up one problem in the old rules: Spotlight indexing the morning's exports made camera items look "open" (nine of them in one run) and moved the disc boundaries from run to run. After the fix, five runs in a row gave the identical plan. While this report was written, an export from the Mac grew Pictures to 6,908 finished files (80.20 GiB at 11:43): three full discs and 84% of a fourth. Disc 1 was the same at every count, because new exports sort after the camera folder, so it can be made and burned while the export runs.

![The app on the real ~/Pictures at 11:36, with an export still arriving](images/pictures/real-2-after-spotlight-fix.png)

*The app on the real `~/Pictures` at 11:36, during an export still in progress: disc 1 is unchanged at 99.7%, disc 2 grows as files finish, and 2,485 items still arriving wait for a later disc.*

---

## Abstract

The Blu-ray Archiver splits a folder into Blu-ray-sized dated folders, burns them at 4x with verify, and files each verified folder in `~/Downloads/Burned`. Until now its only source was the VM download folder, SharedVM. This lab adds `~/Pictures` as a second source, for a workflow that exports photos out of the Photos library instead of keeping them in it. Photo libraries are skipped whole; exported folders and screenshots (including new screenshots, which macOS saves loose in `~/Pictures`) are paired by name, packed in alphabetical order by their exact on-disc size, moved into `Pictures-YYYY-MM-DD` folders, and burned like the SharedVM discs. Folders in Pictures that end up empty are removed, so the exports leave Pictures as they go to disc. The empty screen of either source now suggests the other. A sparse-file mirror of the real folder (the same names, sizes and dates, no data, almost no disk space) and a fake drive let every step, including the burn and the move to Burned, be tested without touching real files or the burner. Measured on the real folder at 11:27, the split was one full disc (99.7%) and one half disc (51.3%); an export running during the lab grew it to three full discs and 84% of a fourth by 11:43, with disc 1 unchanged. A Spotlight-related nondeterminism in the "file still open" rule was found and fixed.

## I. Introduction

Paul keeps photos by exporting them from the Photos library into ordinary folders in `~/Pictures` (a camera card import, a month of iPhone photos, saved images, a folder of screenshots), not by leaving them in the library. Those folders, not the library, are what should go to disc. They should follow the same procedure SharedVM already follows: preview, stage into dated disc folders, burn at 4x, verify, and file in Burned [5], [6]. Screenshots are part of it: this Mac saves new screenshots loose at the top of `~/Pictures` (`defaults read com.apple.screencapture location` returns `~/Pictures` [4]), and they are archived the same way.

Three constraints shaped the design. The Photos library is a package that Photos manages as one whole, and macOS refuses to let ordinary programs list it ("Operation not permitted"), so it must be skipped, never read. Pictures is live: screenshots arrive at any moment and, as this lab showed, whole exports arrive while you work. And the SharedVM rules must not change for SharedVM.

## II. How It Works, in Three Passes

### A. For a five-year-old

Your pictures live in a big box called Pictures. Inside the box is a locked treasure chest, the Photos library, and the app never opens it. Everything else in the box (the camera pictures, the phone pictures, the screenshots) gets lined up from A to Z and packed into disc-sized bags, as full as a bag can get. A brand-new screenshot waits five minutes, like cookies cooling, before it goes in a bag. Each full bag is burned onto a shiny disc, checked, and put on the "Burned" shelf, and the empty folders it came from go away, so the box gets tidy. Fig. 1 shows the whole box and where things go; Fig. 2 shows what you can ask the app to do.

<img src="images/pictures/fig1-context.svg" width="100%" alt="Fig. 1: Context view">

<img src="images/pictures/fig2-usecases.svg" width="100%" alt="Fig. 2: Use-case view">

### B. For a layperson

The app does nothing on its own; it shows what `bluray.py` decides, and `bluray.py` asks macOS three questions: who has a file open (`lsof`), how big a set of files is exactly as a disc (`hdiutil`), and where screenshots go (`defaults`). It answers with a plan. Choosing **Pictures** in the header's *Splitting* menu (or clicking **Split Pictures** on an empty screen) points every step at `~/Pictures`. The plan walks the folder, skips any photo library whole, groups files that share a name (a camera's JPG and RW2 raw, an iPhone's HEIC, MOV and .xmp), holds back anything changed in the last 5 minutes or open for writing, and fills each disc in alphabetical order until the next item would not fit. **Make Disc Folders** moves the files into `~/Downloads/Pictures-2026-12-09` with their folder paths kept and removes the folders it emptied, except the screenshot folder if screenshots are saved into one. **Burn** writes at 4x, verifies, ejects, and moves the folder into `~/Downloads/Burned`. **Move Back** undoes a disc folder and recreates its folders. Fig. 3 shows the parts; Fig. 4 shows one pass through them.

<img src="images/pictures/fig3-components.svg" width="100%" alt="Fig. 3: Component view">

<img src="images/pictures/fig4-activity.svg" width="100%" alt="Fig. 4: Activity view">

### C. For the engineer

A disc is filled by the longest alphabetical prefix of ready items whose exact image size fits. The estimate (1) to (2) seeds the search, and the exact size H(n) from `hdiutil makehybrid -print-size` [2] on hard links of the first n items settles it: a gallop forward from the estimate, then bisection, so a disc of hundreds of items costs a handful of measurements (five for disc 1, one for disc 2, Fig. 5). Readiness (7) changed in this lab: an open file now holds an item back only if the opener is not one of macOS's indexers, or is one but has the file open for writing. The prune rule (8) is what makes "the folders move to Burned": SharedVM keeps its top-level folders (k = 1) because the VM writes into them, and Pictures keeps none (k = 0) except the screenshot folder. Fig. 6 gives the resulting life of one file.

```
(1)  b(f)  = ⌈ s_f / 2048 ⌉ + 2                       blocks for one file
(2)  B̂(S)  = F + Σ_{g∈S} Σ_{f∈g} b(f)                 estimated blocks for item set S
(3)  L     = C − m                                     usable blocks per disc
(4)  H(n)  = hdiutil makehybrid -print-size of items 1..n (hard links), in blocks
(5)  n*    = max { n : H(n) ≤ L }                      items on this disc
(6)  φ     = H(n*) / C                                 fill of the disc
(7)  ready(g) ⇔ t − max_{f∈g} t_f ≥ 5 min  ∧  ∄ open o of a file of g with
                (proc(o) ∉ R  ∨  mode(o) ∈ {w, u})
(8)  remove d after a move ⇔ d is empty ∧ depth(d) > k ∧ d ∉ K
(9)  T     ≈ 2 · H(n*) · 2048 / (4.5 MB/s · x)          write + verify time at speed x
(10) D̂     = B̂ / L                                    "about N discs" on the suggestion
```

| Symbol | Meaning | Value here |
| --- | --- | --- |
| f, s_f | a file and its size in bytes | |
| g | an item: the files in one folder sharing a name before the extension | 1,754 items |
| S | a set of items, in alphabetical order of path (case ignored) | |
| F | fixed filesystem overhead in the estimate | 2,048 blocks |
| C | blocks on a blank BD-25 (`drutil status`) [1] | 12,219,392 |
| m | safety margin, 16 MiB / 2,048 B | 8,192 blocks |
| L | usable blocks | 12,211,200 (23.29 GiB) |
| H(n) | exact size of the first n items as an HFS+/ISO 9660/Joliet/UDF hybrid [2], [7], [8] | disc 1: 12,180,248 |
| n* | the largest n that fits | disc 1: 612 |
| φ | fill | 99.7% and 51.3% |
| t, t_f | now, and a file's modification time | |
| o, proc(o), R | an open file, the process holding it, and macOS's readers: `mdworker*`, `mds*`, `Spotlight`, `corespotlightd`, Quick Look, `mediaanalysisd`, `photoanalysisd` … | |
| mode(o) | `lsof -F a` access mode: r, w, u, or blank for a memory map [3] | |
| d, k, K | a folder; the levels kept below the source; folders never removed | SharedVM 1, ∅; Pictures 0, {screenshot folder if inside} |
| x | burn speed | 4 |
| T | burn time; disc 1 at 4x | ≈ 46 min |
| B̂, D̂ | estimate and estimated discs | 1.51 discs (exact: 1.513) |

<img src="images/pictures/fig5-sequence.svg" width="100%" alt="Fig. 5: Sequence view">

<img src="images/pictures/fig6-states.svg" width="100%" alt="Fig. 6: State view">

## III. Implementation

All rules stay in `bluray.py`; the app only shows them.

| Where | Change |
| --- | --- |
| `bluray.py` | Photo libraries (`.photoslibrary`, `.photolibrary`, `.migratedphotolibrary`, `.aplibrary`, `Photo Booth Library`) are skipped whole at any depth and reported as "Left alone". |
| | Disc folders are named after the source: `--prefix` defaults to the queue folder's name, so `--queue ~/Pictures` makes `Pictures-2026-12-09`, `-Part2` …; SharedVM is unchanged. |
| | New `sources` command: a half-second estimate of what SharedVM and Pictures hold (files, bytes, about how many discs, libraries left alone). |
| | Keep rule: in Pictures, a folder left empty by a move is removed, except the folder screenshots are saved into (read from `defaults`); in SharedVM the top-level folders stay, as before. |
| | Open-file rule: reads and memory maps by macOS's indexers no longer hold a file back; any write, and any other program's open, still does. |
| | `unstage` refuses to move a disc folder back into the wrong source ("Pictures-2026-12-09 was made from Pictures, not SharedVM"). |
| | A clear error if macOS denies reading the source folder; wording "not finished yet" instead of "still downloading". |
| App | Header: *Splitting* is now a menu (SharedVM, Pictures with their sizes, Other Folder…). File menu: Split SharedVM, Split Pictures. |
| | When the folder being split has no full disc, step 1 suggests the other folder with its size and a **Split …** button (Fig. 2, Section V). |
| | Step 1 lists libraries left alone; step 2 and its confirmation say emptied folders go too; at most three "not finished yet" lines, then "… and N more". |
| Tests | `tests/test_pictures.py` (20 checks), `tests/mirror_pictures.py` (sparse mirror), `tests/holdopen.c` (holds a file open as a named process). |

Rebuilt with `app/build.sh` and installed at `~/Applications/Blu-ray/Blu-ray Archiver.app` (ad hoc signature). macOS may ask again for Downloads access on first launch.

## IV. Test Data and Simulations

### A. Method

The simulation is a **sparse mirror**: every finished file in `~/Pictures` outside the library, recreated with the same path, size and dates but no data (at 11:27, 2,509 files and 35.18 GiB in 8 KB of disk; at the last run, 4,036 files and 70.51 GiB), plus a stand-in Photos library made unreadable as macOS makes the real one, a Photo Booth library, and an empty SharedVM. A fake drive (`BLURAY_FAKE_DRIVE`) stands in for the burner, and the burn test puts a fake `drutil` first on the path and refuses to run unless that fake answers first. The real folder was only ever read: every real run was a plan, a source estimate, or the app's read-only preview, and `~/Downloads` was compared before and after each one (unchanged).

### B. Regression suite (`python3 -I tests/test_pictures.py`, 59 s)

Every expected number is derived from the mirror the suite builds, so it holds however Pictures grows. The last run (11:41) mirrored 4,036 finished files, 70.51 GiB:

| # | Test | Last run | Result |
| --- | --- | --- | --- |
| 1 | Source estimate counts every exported file, none from either library | 4,036 files, about 3.03 discs | pass |
| 2 | SharedVM is the current folder; Pictures is offered | | pass |
| 3 | Discs named `Pictures-DATE`, `-Part2` …; all full but the last | 99.7 + 86.8 + 93.7 + 22.6% | pass |
| 4 | Every disc fits L | largest 12,180,248 ≤ 12,211,200 | pass |
| 5 | Every exported file is planned; nothing from a library | | pass |
| 6 | Camera JPG + RW2 pairs stay together | 707 pairs | pass |
| 7 | "Removes empty folders" is on for Pictures, off for SharedVM | | pass |
| 8 | Open files: an indexer's read and memory map don't hold a file; an indexer's write and another program's read do | held: the write and `ffmpeg` only | pass |
| 9 | Make (full discs): one folder per full disc with its planned files | 1,189 · 1,216 · 612; 1,019 left | pass |
| 10 | Make (with partial): Pictures keeps only its libraries and Finder files | | pass |
| 11 | Every file is in a disc folder | 4,036 in 4 | pass |
| 12 | Library fingerprint (names, sizes, dates, inodes) unchanged | | pass |
| 13 | Each source lists only its own disc folders | | pass |
| 14 | A Pictures disc can't be moved back into SharedVM | | pass |
| 15 | Move Back returns the files and recreates their folders | 1,019 files, 3 folders | pass |
| 16 | A screenshot folder inside Pictures stays (empty) when screenshots are saved into it | | pass |
| 17 | A finished loose screenshot is added; one taken 30 seconds ago waits | | pass |
| 18 | SharedVM unchanged: emptied top-level folders stay, deeper ones go | | pass |
| 19 | Burn (fake `drutil -speed 4 -verify -eject`), then the folder moves to Burned | | pass |
| 20 | Library fingerprint still unchanged at the end | | pass |

**20 of 20 passed**, as they had at 11:30 on the 2,506-file mirror. Two failures along the way are worth recording, because both came from Pictures being live. The first version hard-coded 2,506 files and failed four checks when an 11:23 screenshot arrived (the tool, correctly, held it back for 5 minutes). Later, the mirror itself stopped with an error when the export renamed a file between listing it and reading it. The suite now leaves out files changed in the last 10 minutes, skips files that vanish, and derives its expectations from the mirror.

### C. The real folder

| Measure | Value |
| --- | --- |
| Finished files outside the library (11:27) | 2,506 in 1,754 items, 37,770,619,681 bytes (35.18 GiB) |
| Left alone | `Photos Library.photoslibrary` |
| Source estimate (`sources`, 0.56 s) | about 1.51 discs, 1 full |
| Exact plan (`plan`, 7–9 s) | disc 1: 612 items, 1,189 files, 23.22 GiB, 12,180,248 blocks, 99.7% · disc 2: 1,142 items, 1,317 files, 11.95 GiB, 6,272,561 blocks, 51.3% |
| `hdiutil` measurements | disc 1: 5 (612, 621 ✕, 616 ✕, 614 ✕, 613 ✕) · disc 2: 1 |
| Burn time at 4x (9) | disc 1 ≈ 46 min |
| Live export (below) | disc 1 identical at every count |

![What goes on each disc, by folder](images/pictures/chart-discs.svg)

| Folder | Disc 1 | Disc 2 |
| --- | --- | --- |
| 2024-04-24 camera | 612 items, 1,189 files, 23.22 GiB (577 JPG + RW2 pairs, 35 MP4) | 141 items, 271 files, 4.94 GiB |
| iphoneNovember2026 | | 75 items, 120 files, 5.55 GiB (HEIC, MOV + .xmp) |
| Saved | | 60 items, 60 files, 0.02 GiB |
| Screenshots | | 866 items, 866 files, 1.45 GiB |
| **Total** | **23.22 GiB, 99.7%** | **11.95 GiB, 51.3%** |

During the lab an export from Photos into `Pictures/iphone2026bigbig` (and more screenshots) ran. Each reading below is a full exact plan of the real folder:

| Time | Finished files | GiB | Discs (fill) | Held back |
| --- | --- | --- | --- | --- |
| 11:27 | 2,506 | 35.18 | 99.7 · 51.3 | 0 |
| 11:36 | 2,743 | 38.02 | 99.7 · 63.5 | 2,485 items |
| 11:42 | 6,894 | 73.54 | 99.7 · 90.1 · 98.2 · 28.3 | 1 (a video being written) |
| 11:43 | 6,908 | 80.20 | 99.7 · 99.9 · 60.6 · 84.3 | 2 items |

Disc 1 (612 items of `2024-04-24 camera`, 12,180,248 blocks) never changed, since everything new sorts after it. Disc 3 at 11:43 shows the cost of strict alphabetical order: the next item, `iphone2026bigbig/IMG_2732`, is a single 10.91 GiB video, so disc 3 closes at 60.6% and the video starts disc 4.

### D. Finding: Spotlight moved the disc boundary

The photos were exported into Pictures this morning, and Spotlight was still indexing them. Its worker (`mdworker_shared`) opens or memory-maps each file for a moment, and the old rule held back any item with any open file. So the plan depended on what Spotlight happened to be reading:

| Runs | Rule | Finished files planned | Disc 1 / disc 2 |
| --- | --- | --- | --- |
| 3 runs | old: any open holds | 2,506 · 2,496 · 2,495 | 99.7 / 51.3 · 99.9 / 48.4 · 99.8 / 45.1 |
| 3 runs | indexer reads don't hold | 2,504 · 2,500 · 2,506 | 99.5 / 51.3 · 99.9 / 50.7 · 99.7 / 51.3 |
| 5 runs | indexer reads and memory maps don't hold | 2,506 every time | 99.7 / 51.3 every time |

A 12-sample `lsof` trace showed why the middle row was not enough: Spotlight's memory maps carry a blank access mode, not `r`. The fix never relaxes the rule for writes or for any other program (test 8), so a file the VM or an editor is still writing still waits.

![Before the fix: nine camera items held back while Spotlight indexed them](images/pictures/real-1-before-spotlight-fix.png)

*Before the fix (real folder): nine camera items held back as "open by another process" while Spotlight read them, and disc 2 dropped to 45.1%.*

## V. Suggested Use, Step by Step

1. Open **Blu-ray Archiver**. If SharedVM has no full disc, step 1 shows **Pictures** with its size and a **Split Pictures** button; otherwise choose **Pictures** from the *Splitting* menu at the top right (or File › Split Pictures).

   ![SharedVM with only part of a disc suggests Pictures](images/pictures/app-1-suggest-pictures.png)

2. **Preview.** Wait for the bars (about 10 seconds). Click a disc to see its files. The line *Left alone: Photos Library.photoslibrary* confirms the library is out of it. If an export is still running, the hourglass lines say how many items are still arriving: let it finish, then click **Check Again**.

   ![The Pictures preview](images/pictures/app-2-pictures-preview.png)

3. **Make Disc Folders.** Click **Make 1 Disc Folder** and confirm. `Pictures-2026-12-09` appears in step 3; the camera folder stays in Pictures with the rest of its files. Tick *Also make the partial disc* only when you want to burn the half disc now.
4. **Burn.** Plug the burner straight into the Mac on USB power (round 5V cable unplugged), insert a blank BD-R, click **Burn…**, check the ticks, and click **Burn at 4x**. About 46 minutes. When the notification says burned and verified, label the disc `Pictures-2026-12-09`; its folder is now in `~/Downloads/Burned`.

   ![Burning disc 1; Pictures empty, SharedVM suggested](images/pictures/app-4-burning-suggest-sharedvm.png)

5. When Pictures has nothing left to fill a disc, its empty screen suggests **Split SharedVM**, and the other way round.

While an export is still copying in, the discs after the first may change from one Check Again to the next. Disc 1 can be made on its own at any time from Terminal: `~/code/bluray/bluray.py stage --queue ~/Pictures --max-parts 1`.

## VI. Discussion and Limits

- **Not yet done on real files:** Make Disc Folders and the burn. Both were run on the mirror only; the real Make waits for Paul's go-ahead, and the burn is Paul's to start (the burner was unplugged during the lab).
- **One source at a time.** A disc holds one source's files, so Pictures and SharedVM never share a disc, and step 3 lists the disc folders of the source being split.
- **Partial discs.** The last disc grows with each export; making it early spends a disc on part of its capacity.
- **Alphabetical order and big videos.** Items go on in order, and an item that does not fit closes the disc. A 10.91 GiB video closed disc 3 at 60.6% at 11:43. Letting small items from later in the order fill the gap would recover most of that space but break the A-to-Z order of the discs; that is a choice for Paul, not made here.
- **Live exports.** The 5-minute rule held back every file still being written (2,485 items at 11:36), so nothing half-copied was planned, but the plan after disc 1 changed with each reading. Make the later discs after the export finishes.
- **What stays behind.** The folder metadata of an export folder (a Finder color, a custom icon) is not carried to the disc folder; files, paths, dates, locks and hidden files are.
- **Indexer list.** The readers in R are matched by process name. A new macOS indexer with another name would make files wait (the safe direction) until it is added.

## VII. Conclusion

`~/Pictures` now archives like SharedVM: exports and screenshots in, Photos library out, one exact disc at a time, then Burned. At 11:27 on 9 December 2026 that was one full BD-25 at 99.7% and a half disc, predicted on the empty screen to within 0.003 discs; by 11:43 a running export had made it three full discs and most of a fourth, with disc 1 unchanged throughout. The lab also made the plan deterministic while Spotlight indexes new exports, and left a 20-check test suite that runs on a mirror of the real folder without touching it.

## References

[1] Apple Inc., *drutil(1): interact with CD/DVD burners*, macOS manual page.

[2] Apple Inc., *hdiutil(1): manipulate disk images*, macOS manual page, `makehybrid -print-size`.

[3] V. A. Abell, *lsof(8): list open files*, manual page, `-F` field output (`a`: access mode).

[4] Apple Inc., *screencapture(1)* and `com.apple.screencapture location` default, macOS.

[5] P. Richeson and Claude Code, "SharedVM Blu-ray Lab Report," `docs/SharedVM Blu-ray Lab Report.md`, Nov. 2026.

[6] P. Richeson and Claude Code, "Blu-ray Archiver Guide," `docs/Blu-ray Archiver Guide.md`, Dec. 2026.

[7] Optical Storage Technology Association, *Universal Disk Format Specification*, Rev. 2.60, Mar. 2005.

[8] *Information processing — Volume and file structure of CD-ROM for information interchange*, ISO 9660:1988.
