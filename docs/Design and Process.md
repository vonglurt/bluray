# Blu-ray Archiver: Design and Process

2026-12-31 · How the app is put together, how it got that way, and the template each design decision is written in. For how to use the app, see the [Blu-ray Archiver Guide](Blu-ray%20Archiver%20Guide.md).

Contents: [The design in one picture](#the-design-in-one-picture) · [The rules that held](#the-rules-that-held) · [The process](#the-process) · [The decisions](#the-decisions) · [How the pictures are made](#how-the-pictures-are-made) · [The template](#the-template) · [Still open](#still-open)

![The Blu-ray Archiver window on 31 December 2026](images/app-main.png)

---

## The design in one picture

```mermaid
flowchart LR
    W["Blu-ray Archiver<br/>(SwiftUI window)<br/>shows and asks"] -- "runs, reads JSON" --> B["bluray.py<br/>plans, measures, moves,<br/>checks, burns, advises"]
    T["Terminal<br/>./bluray.py ..."] -- "runs" --> B
    B -- "calls" --> M["macOS tools<br/>hdiutil: exact disc size<br/>drutil: burn and verify<br/>lsof: is a file in use?"]
    B -- "moves files, logs each move" --> F

    subgraph F["~/Downloads"]
        direction LR
        Q["SharedVM or ~/Pictures<br/>the queue"] -- "2 Make Disc Folders" --> D["NAME-YYYY-MM-DD<br/>one disc's files"]
        D -- "Move Back" --> Q
        D -- "3 Burn, once verified" --> X["Burned<br/>same folder names"]
    end
```

The window never decides anything. It runs `bluray.py`, reads the JSON it prints, and draws it. Progress comes as `@progress` lines on standard error. Whatever the window can do, the same command does in Terminal, and the two cannot disagree because there is only one set of rules.

| Part | Size | What it does |
| --- | --- | --- |
| `bluray.py` | about 1,600 lines of Python, standard library only | Every rule: what goes on which disc, what waits, what may be burned, what a failure means |
| `app/Sources/` | about 1,960 lines of Swift in six files | The window, its sheets, and a mode that draws itself to a picture for the documents |
| `burnwatch.sh`, `eject.sh` | two shell scripts | Record a burn from the outside; free a disc that macOS won't eject |

---

## The rules that held

These came out of the decisions below and have not been broken since.

1. **Nothing is deleted.** Files move, every move is logged, and Move Back reverses it.
2. **Nothing moves in Preview.** The first step only looks.
3. **Measure, don't estimate.** A disc is sized by asking macOS how big it will write it.
4. **A file in use waits.** Changed in the last 5 minutes, or open in another program: it goes on a later disc.
5. **Only a verified disc counts.** The folder is filed in Burned after the disc was read back and matched, and never before.
6. **While a disc burns, the drive is left alone.** No status checks, no second burn, no install.
7. **No test can start a burn.** Tests run against a fake drive and a queue of empty files.
8. **Every change is shown with a picture and written down.**

---

## The process

Each change went around the same loop. The loop is short on purpose: the real test is a real disc, and a disc takes an hour or two to burn and verify.

```mermaid
flowchart TD
    A["Paul asks, in his own words"] --> B["Look first: measure, read the logs,<br/>find what the Mac already knows"]
    B --> C["Put the rule in bluray.py"]
    C --> D["Show it in the window"]
    D --> E["Check it without the drive:<br/>fake drive, demo queue, snapshot picture"]
    E -- "wrong" --> C
    E -- "right" --> F["Write it down, with the picture"]
    F --> G["Commit and push"]
    G --> H["Paul uses it on a real disc"]
    H -- "what he saw" --> A
```

Three habits make the loop work:

- **Paul's words start each change and are kept in the record**, corrected for spelling and grammar and never for meaning.
- **A wrong conclusion is corrected in the record, not erased.** On 31 December the drive's laser was blamed after a fresh blank failed; Paul then burned the folder directly and it worked. Both the claim and its correction are in [Burn Troubleshooting](Burn%20Troubleshooting.md).
- **What was not tested is said.** Each record ends with what is still open.

---

## The decisions

Each one is written in [the template](#the-template) at the end of this page.

### 1. One script decides; everything else only asks

| | |
| --- | --- |
| **When** | 24 November 2026 |
| **Problem** | A 41 GB download folder had to go onto discs without splitting a video from its transcript and without touching files still downloading. |
| **Tried** | Working out the split by hand in Finder. |
| **Decided** | One script, `bluray.py`, holds every check and every move. Anything with buttons runs the script and shows what it says. |
| **Shows as** | Every button in the window has a command: `plan`, `stage`, `burn`, `unstage`. |
| **Checked by** | The first split and burn, recorded in the [SharedVM Blu-ray Lab Report](SharedVM%20Blu-ray%20Lab%20Report.md). |

### 2. One window, not a chain of message boxes

| | |
| --- | --- |
| **When** | 1 December 2026 |
| **Problem** | The first buttons were five small apps that talked through dialog boxes. A plan of thirty lines does not fit in a dialog, and a row of prompts hides what is going on. |
| **Paul said** | "The message box was a bad choice." |
| **Decided** | One real window that shows the drive, the plan, the folders and the burned discs at once, top to bottom in the order of the work. Confirmations stay only where files move or a disc burns. |
| **Shows as** | The three numbered steps. The five old apps are kept in `gui/` for reference. |
| **Checked by** | Snapshot pictures of every screen, in the [guide](Blu-ray%20Archiver%20Guide.md). |

![Before anything moves: the plan, the Make button and the burned list](images/app-1-preview.png)

### 3. Measure each disc the way macOS will write it

| | |
| --- | --- |
| **When** | 24 November 2026 |
| **Problem** | Adding up file sizes does not give the size of a burned disc: the file system adds its own tables, and thousands of small files add more. |
| **Decided** | Ask `hdiutil makehybrid -print-size` for the exact size, and size against the blank that is in the drive (a BD-25 when there is none). Fill in alphabetical order and never skip ahead to pack tighter, so a disc is easy to find later. |
| **Shows as** | The percent on each disc bar; an orange bar for a last disc that is not full. |
| **Checked by** | `SharedVM-2026-12-30-Part5` was planned at 12,194,744 blocks for a disc of 12,219,392, which is 99.8%, and it burned and verified. |

### 4. A file in use waits for a later disc

| | |
| --- | --- |
| **When** | 24 November 2026; corrected 9 December |
| **Problem** | The queue is a live download folder. Moving a file that is still being written cuts it off. |
| **Decided** | A file changed in the last 5 minutes, or held open by another program, is left for a later disc and listed under the plan. |
| **Found later** | Spotlight indexing newly exported photos made them look open, which moved the boundary between two discs. Since 9 December, macOS's own indexers reading a file do not count. |
| **Shows as** | "Still downloading, left for a later disc", and **Check Again**. |
| **Checked by** | `tests/holdopen.c` holds a file open during the tests; the before and after are in the [Pictures Archiving Lab Report](Pictures%20Archiving%20Lab%20Report.md). |

### 5. Pictures is a second folder, and the photo library is never touched

| | |
| --- | --- |
| **When** | 9 December 2026 |
| **Problem** | Photos exported out of the Photos library, and screenshots, pile up in `~/Pictures` beside the library itself. |
| **Paul said** | Screenshots "get exported, and moved into Burned, and staged like the rest." |
| **Decided** | The same three steps work on `~/Pictures`. Any photo library is skipped whole and never read. A photo stays on the same disc as its raw file and sidecars. A folder emptied by a move is removed. |
| **Shows as** | The **Splitting** menu at the top right, and the other folder offered when the current one has no full disc. |
| **Checked by** | `make test`: a mirror of the real folder made of empty files, with a fake drive. See [Still open](#still-open). |

![With only part of a disc in one folder, the other is offered](images/pictures/app-1-suggest-pictures.png)

### 6. A failed burn is not a burned disc

| | |
| --- | --- |
| **When** | 23 and 24 December 2026 |
| **Problem** | `drutil` exits with success even when it prints "Burn failed". A failed disc was counted as burned and its folder was filed. |
| **Decided** | The script reads what the tool printed and does not trust the exit code. Only "verified" moves a folder. A failed folder stays in step 3 and remembers its failure. The Burn sheet can also build a disc image first. |
| **Shows as** | A failed folder keeps its **Burn…** button and says the last burn failed. |
| **Checked by** | Replaying the tool's real failure output through the script. |

### 7. A failed burn says what to try next

| | |
| --- | --- |
| **When** | 31 December 2026 |
| **Problem** | One folder failed five times in a row. Blanks were swapped and the Mac was restarted before anyone read what the drive had said: its laser could not calibrate, and nothing had been written, so the same disc was still good. |
| **Paul said** | "We should have a flowchart of decisions." Then: "Can we provide a checklist popup info box [with the] next suggestion, especially at two fails?" |
| **Decided** | The script reads the drive's own error from macOS's recording log, sorts it into one of five kinds, counts failures in a row, and returns a checklist. The second failure in a row adds the charger, the cable and a different blank. The next attempt is preset: the speed, and folder or image. |
| **Shows as** | A sheet that opens when the burn ends, orange after one failure and red from the second, with a box to tick for each step. |
| **Checked by** | The month's real failures replayed through the script; snapshot pictures of both sheets. Not yet seen opening by itself after a real failed burn. |

![After the second failure in a row](images/burn/advice-twice.png)

---

## How the pictures are made

Every picture in the documents except the first on this page is drawn by the app itself, with no drive and none of Paul's files:

| Setting | What it does |
| --- | --- |
| `BLURAY_SNAPSHOT=FILE.png` | The app draws one screen to a picture and quits. |
| `BLURAY_SNAPSHOT_STEPS` | Which screen, and in what state: a disc list, the Burn sheet, the advice sheet after two failures. |
| `BLURAY_QUEUE`, `BLURAY_DEST` | Point the script at a demo queue of empty files that have a size and use no space. |
| `BLURAY_FAKE_DRIVE` | A drive that is described, not asked. Nothing is sent to the real one. |
| `BLURAY_LOGS` | Keeps test records out of the real records. |

So a picture in a document is also a test: if the screen changes, the picture is drawn again and looked at before it is committed. The first picture on this page is the real window, taken by Paul on 31 December.

---

## The template

Copy this for the next decision. Keep each cell to a sentence or two; if a cell has nothing true to say, leave it out.

```markdown
### N. The decision, as one plain sentence

| | |
| --- | --- |
| **When** | The date. |
| **Problem** | What went wrong or was missing, with its numbers. |
| **Paul said** | His words, corrected, in quotation marks. |
| **Tried** | What was tried first and why it was not enough. |
| **Decided** | The rule, where it lives in `bluray.py`, and what the window shows. |
| **Found later** | Anything that changed the decision afterward. |
| **Shows as** | The button, label or sheet a person sees. |
| **Checked by** | The test, the replay or the real disc, and what was not checked. |

![What it looks like](images/NAME.png)
```

---

## Still open

- `make test` fails at one check as of 31 December. The test mirrors the real `~/Pictures`, which now holds about 43% of a disc, and the check expects at least one full disc. Whether the test or the rule should change is not decided.
- The advice sheet has not yet been seen opening by itself after a real failed burn.
- `burn --verbose` and the burn watcher are in the command line only, not in the window.
- The app is built for one Mac and one burner. It has not been run on another setup.
