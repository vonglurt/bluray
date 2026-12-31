#!/usr/bin/env python3
"""Split the SharedVM download queue (or ~/Pictures) into Blu-ray-sized dated folders, then burn them.

  bluray.py status                  drive, disc, queue and disc-folder checks (read-only)
  bluray.py plan                    show what `stage` would move (read-only)
  bluray.py drive                   quick: the drive and disc, or the burn that is running
  bluray.py sources                 quick: what is waiting in SharedVM and in Pictures (read-only estimate)
  bluray.py preview                 build ~/Downloads/Blu-ray Preview: one folder of aliases per disc (moves nothing)
  bluray.py stage                   move files into SharedVM-YYYY-MM-DD[-PartN] folders, one per full disc
  bluray.py add PATH... [--to DIR]  move chosen files or folders (files keep their same-name partners) into a disc folder
  bluray.py folders                 list the disc folders waiting to be burned
  bluray.py burn FOLDER             burn at 4x, verify, eject, then move the folder into Burned/
  bluray.py unstage FOLDER          undo: move a disc folder's files back into the queue

The queue is ~/Downloads/SharedVM unless --queue names another folder; disc folders are named after
the queue (--queue ~/Pictures makes Pictures-YYYY-MM-DD). In Pictures, photo libraries (Photos
Library.photoslibrary, Photo Booth Library ...) are never read or moved: Photos keeps those. The
exported folders, screenshots included, go on discs like everything else, and a folder in Pictures
that a move leaves empty is removed (in SharedVM the top-level folders stay for the VM).

Rules: items go in alphabetical order of their path (ignoring case); a video and its transcript
(same name, different extension, same folder) always move together; a disc is closed as soon as
the next item would not fit, measured with the exact size macOS burns (hdiutil, run on hard links,
so nothing is copied). Subfolders are included: every file keeps its folder path on the disc, and
a folder too big for one disc continues on the next disc under the same path. Empty folders and
hidden files inside subfolders are kept too.
Only finished files are taken: not open by any process, unchanged for --settle minutes, and, at
the top of the queue where the VM downloads, no .part/.temp sibling. Every move is logged to logs/.

The Blu-ray Archiver app (app/build.sh) runs these commands; see docs/Blu-ray Archiver Guide.md.
BLURAY_QUEUE, BLURAY_PICTURES and BLURAY_DEST override the default folders, BLURAY_LOGS the log
folder, BLURAY_SCREENSHOTS the folder screenshots are saved to. macOS only (drutil, hdiutil, lsof).
Python 3.8+, standard library only.
"""
import argparse
import datetime as dt
import errno
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BLOCK = 2048                 # optical sector size, bytes
FIXED_BLOCKS = 2048          # filesystem structures (~4 MB) in the first estimate; hdiutil then measures exactly
PER_FILE_BLOCKS = 2          # directory record + file entry per file, in the first estimate
MEDIA_BLOCKS = {"bd25": 12_219_392, "bd50": 24_438_784, "bd100": 48_878_592, "bd128": 62_500_864}
DEFAULT_MEDIA = "bd25"       # disc size used when there is no blank disc in the drive
TEMP_RE = re.compile(r"(\.part(-Frag\d+)?|\.ytdl|\.tmp|\.crdownload|\.temp\.[^.]+|\.f\d+\.[^.]+)$", re.I)
JUNK = (".DS_Store", ".localized")
LOG_DIR = Path(os.environ.get("BLURAY_LOGS") or Path(__file__).resolve().parent / "logs")
BURNED = "Burned"            # burned disc folders move here, next to where they were
PREVIEW = "Blu-ray Preview"  # aliases only; rebuilt by every preview
SUMMARY = "Summary.txt"      # the preview's printable list
SIZING = ".bluray-sizing-"   # + pid: hidden folder of hard links used to measure a disc
# Folders an app manages as one whole: never read, split or moved (Photos, iPhoto, Aperture, Photo Booth).
LIBRARY_RE = re.compile(r"\.(photoslibrary|photolibrary|migratedphotolibrary|aplibrary)$|^Photo Booth Library$", re.I)


def default_queue():
    return Path(os.environ.get("BLURAY_QUEUE") or "~/Downloads/SharedVM").expanduser()


def pictures_dir():
    return Path(os.environ.get("BLURAY_PICTURES") or "~/Pictures").expanduser()


def screenshot_dir():
    """Where macOS saves new screenshots (System Settings, or Screenshot.app > Options)."""
    if os.environ.get("BLURAY_SCREENSHOTS"):
        return Path(os.environ["BLURAY_SCREENSHOTS"]).expanduser()
    r = run(["defaults", "read", "com.apple.screencapture", "location"]) if shutil.which("defaults") else None
    loc = r.stdout.strip() if r and r.returncode == 0 else ""
    return Path(loc).expanduser() if loc else Path("~/Desktop").expanduser()


def keep_rule(queue):
    """What a move out of `queue` leaves standing when it empties a folder: (keep_depth, keep).

    SharedVM keeps its top-level folders (Pictures, Screenshots ...): the VM saves new files into
    them. Pictures keeps none: its folders are one-off exports, and once their files are in a disc
    folder the empty folder goes too. The one exception is a folder that screenshots are saved
    into, so the next screenshot has somewhere to land."""
    if Path(queue).resolve() != pictures_dir().resolve():
        return 1, frozenset()
    shots = screenshot_dir()
    return 0, frozenset({shots.resolve()} if shots.is_dir() and is_within(shots, queue) else ())


def libraries_in(folder):
    """Photo libraries at the top of a folder, which are left alone."""
    try:
        return sorted((p.name for p in Path(folder).iterdir() if p.is_dir() and LIBRARY_RE.search(p.name)),
                      key=str.casefold)
    except OSError:
        return []


def fmt(nbytes):
    for unit, size in (("GiB", 1 << 30), ("MiB", 1 << 20), ("KiB", 1 << 10)):
        if nbytes >= size:
            return f"{nbytes / size:.2f} {unit}"
    return f"{nbytes} B"


def short(text, n=48):
    return text if len(text) <= n else text[:n - 1] + "…"


def progress(msg):
    """A status line for the Blu-ray Archiver app, which asks for them with BLURAY_PROGRESS=1."""
    if os.environ.get("BLURAY_PROGRESS"):
        print("@progress " + msg, file=sys.stderr, flush=True)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def is_within(path, folder):
    try:
        Path(path).resolve().relative_to(Path(folder).resolve())
        return True
    except ValueError:
        return False


def unique(path):
    """path, or 'path (2)', 'path (3)' ... whichever doesn't exist yet."""
    n, candidate = 2, path
    while candidate.exists() or candidate.is_symlink():
        candidate = path.with_name(f"{path.name} ({n})")
        n += 1
    return candidate


def prune(path, stop, keep_depth=0, keep=frozenset()):
    """Remove folders left empty, from `path` up toward `stop`: never `stop` itself, never the
    first `keep_depth` levels below it, and never a folder in `keep` (resolved paths). Finder's
    .DS_Store files don't count as content."""
    path, stop = Path(path), Path(stop)
    while path != stop and is_within(path, stop):
        if len(path.resolve().relative_to(stop.resolve()).parts) <= keep_depth or path.resolve() in keep:
            break
        try:
            entries = list(path.iterdir())
        except OSError:
            break
        if any(e.name not in JUNK or e.is_dir() for e in entries):
            break
        for e in entries:
            e.unlink()
        path.rmdir()
        path = path.parent


def tree_files(folder):
    """Every real file under a disc folder (not Finder junk, not aliases), plus its empty folders."""
    files, empty, links = [], [], []
    for root, dirs, names in os.walk(folder):
        root = Path(root)
        for n in dirs:
            if (root / n).is_symlink():
                links.append(root / n)
        real = [n for n in names if n not in JUNK]
        for n in real:
            p = root / n
            (links if p.is_symlink() else files).append(p)
        if root != Path(folder) and not real and not [d for d in dirs if not (root / d).is_symlink()]:
            empty.append(root)
    return files, empty, links


# ---------------------------------------------------------------- drive and disc

def drive_status():
    d = {"present": False, "name": None, "bus": None, "support": None, "media": None, "blank": False,
         "free_blocks": None, "used_blocks": None, "writability": [], "speeds": None}
    if os.environ.get("BLURAY_FAKE_DRIVE"):              # tests: a made-up drive, never the real one
        d.update(json.loads(os.environ["BLURAY_FAKE_DRIVE"]))
        return d
    if not shutil.which("drutil"):
        d["error"] = "drutil not found (macOS only)"
        return d
    for line in run(["drutil", "list"]).stdout.splitlines():
        m = re.match(r"\s*1\s+(.+?)\s{2,}\S+\s+(\S+)\s+(\S+)\s*$", line)
        if m:
            d.update(present=True, name=m.group(1), bus=m.group(2), support=m.group(3))
            break
    if not d["present"]:
        return d
    st = run(["drutil", "status"]).stdout
    m = re.search(r"Type:\s*(.+?)(?:\s{2,}Name:.*)?$", st, re.M)
    d["media"] = m.group(1).strip() if m else None
    for key, label in (("free_blocks", "Space Free"), ("used_blocks", "Space Used")):
        m = re.search(label + r":.*?blocks:\s*(\d+)", st)
        d[key] = int(m.group(1)) if m else None
    m = re.search(r"Writability:\s*(.+)", st)
    d["writability"] = [w.strip() for w in m.group(1).split(",")] if m else []
    m = re.search(r"Write Speeds:\s*(.+)", st)
    d["speeds"] = m.group(1).strip() if m else None
    d["blank"] = "blank" in d["writability"]
    return d


def burning():
    """Burns running now (started by `burn`, from any app or Terminal), read from the process list
    only, so the drive is never asked anything mid-burn."""
    if os.environ.get("BLURAY_FAKE_DRIVE"):              # tests: made-up burns, never the real ones
        return json.loads(os.environ.get("BLURAY_FAKE_BURNS") or "[]")
    out = []
    for line in run(["ps", "-axo", "pid=,etime=,args="]).stdout.splitlines():
        m = re.match(r"\s*(\d+)\s+(\S+)\s+.*?bluray\.py burn (.+?) --speed (\S+)(.*)$", line)
        if not m or int(m.group(1)) == os.getpid() or "--dry-run" in m.group(5) or "--terminal" in m.group(5):
            continue
        secs = 0
        days, _, clock = m.group(2).rpartition("-")
        for part in clock.split(":"):
            secs = secs * 60 + int(part)
        out.append({"pid": int(m.group(1)), "folder": m.group(3), "speed": m.group(4),
                    "elapsed_s": secs + int(days or 0) * 86400})
    return out


def resolve_capacity(args, drive):
    """Blocks per disc: --blocks, else --media, else the blank disc in the drive, else a BD-25."""
    if args.blocks:
        return args.blocks, f"--blocks {args.blocks}"
    if args.media:
        return MEDIA_BLOCKS[args.media], f"--media {args.media}"
    if drive.get("busy"):
        return MEDIA_BLOCKS[DEFAULT_MEDIA], f"a {DEFAULT_MEDIA.upper()} (the drive is busy burning)"
    if drive.get("blank") and drive.get("free_blocks"):
        return drive["free_blocks"], f"the blank {drive['media']} in the drive"
    return MEDIA_BLOCKS[DEFAULT_MEDIA], f"a {DEFAULT_MEDIA.upper()} (no blank disc in the drive)"


def image_blocks(folder, udf_only=False):
    """Exact disc size of a folder, in 2 KB blocks, as macOS would lay it out."""
    cmd = ["hdiutil", "makehybrid", "-print-size", "-o", "/dev/null", str(folder)]
    if udf_only:
        cmd.insert(2, "-udf")
    r = run(cmd)
    m = re.search(r"^\s*(\d+)\s", r.stdout + "\n" + r.stderr, re.M)
    if not m:
        sys.exit(f"hdiutil could not size {folder}:\n{r.stderr.strip()}")
    return int(m.group(1))


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class Sizer:
    """Measures the exact on-disc size of a set of items without moving or copying anything:
    the files are hard-linked, at their disc paths, into a hidden folder next to the disc folders
    and hdiutil sizes that."""

    def __init__(self, dest):
        self.dir = Path(dest) / f"{SIZING}{os.getpid()}"

    def __enter__(self):
        for old in self.dir.parent.glob(SIZING + "*"):            # left behind by a run that crashed
            pid = old.name[len(SIZING):]
            if not (pid.isdigit() and pid_alive(int(pid))):
                self._remove(old, keep_root=False)
        self.dir.mkdir()
        return self

    def __exit__(self, *exc):
        self._remove(self.dir, keep_root=False)

    @staticmethod
    def _remove(folder, keep_root):
        if not folder.is_dir():
            return
        kept = 0
        for root, dirs, names in os.walk(folder, topdown=False):
            for n in names:
                p = Path(root, n)
                st = p.lstat()
                # Only ever delete a second name of a file that still exists elsewhere, or a
                # stand-in that holds no data (st_blocks == 0: sparse, nothing written).
                if p.is_symlink() or n in JUNK or st.st_nlink > 1 or st.st_blocks == 0:
                    p.unlink()
                else:
                    kept += 1
            for n in dirs:
                try:
                    Path(root, n).rmdir()
                except OSError:
                    pass
        if not keep_root:
            try:
                folder.rmdir()
            except OSError:
                pass
        if kept:
            print(f"note: left {kept} file(s) in {folder}: they exist nowhere else", file=sys.stderr)

    def add(self, g):
        for f in g["files"]:
            dst = self.dir / f["rel"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            if f["dir"]:
                dst.mkdir(exist_ok=True)
                continue
            try:
                os.link(f["path"], dst)
            except OSError as e:
                if e.errno == errno.EXDEV:
                    sys.exit(f"{f['path']} is on a different disk from {self.dir.parent}; "
                             f"use --dest on the same disk as the files.")
                if e.errno not in (errno.EPERM, errno.EACCES):
                    raise
                # macOS won't hard-link a locked file (Finder's "Locked", flag uchg): measure a
                # sparse stand-in of the same size instead. It takes no disk space.
                with open(dst, "wb") as fh:
                    fh.truncate(f["bytes"])

    def remove(self, g):
        for f in g["files"]:
            dst = self.dir / f["rel"]
            if f["dir"]:
                try:
                    dst.rmdir()
                except OSError:
                    pass
            else:
                dst.unlink()
            prune(dst.parent, self.dir)

    def clear(self):
        self._remove(self.dir, keep_root=True)

    def blocks(self):
        return image_blocks(self.dir)


# ---------------------------------------------------------------- queue

# macOS's own readers: they open (or memory-map) new files only to index them or draw a thumbnail.
# Read by one of these, a file is still finished: it was exported this morning and Spotlight is
# catching up. Opened for writing by anything, it isn't.
SYSTEM_READERS = ("mdworker", "mds", "Spotlight", "corespotlightd", "managedcorespotlightd", "QuickLook",
                  "quicklookd", "com.apple.quicklook", "WallpaperImageExtension", "mediaanalysisd",
                  "photoanalysisd")


def open_files(folder, recursive=True):
    """Files under `folder` that a process has open, so they may be unfinished. Reads and memory
    maps by SYSTEM_READERS don't count; every other open does, whatever its mode (the VM, an editor ...)."""
    out = run(["lsof", "-F", "pcan", "+D" if recursive else "+d", str(folder)]).stdout
    busy, cmd, mode = set(), "", ""
    for line in out.splitlines():
        tag, value = line[:1], line[1:]
        if tag == "p":
            cmd = mode = ""
        elif tag == "c":
            cmd = value
        elif tag == "f":
            mode = ""
        elif tag == "a":
            mode = value.strip()
        elif tag == "n" and not (mode not in ("w", "u") and cmd.startswith(SYSTEM_READERS)):
            busy.add(os.path.realpath(value))
    return busy


def order(g):
    return g["sort"], g["stem"]


def scan_queue(base, settle_min, start=None, recursive=True):
    """Return (ready, waiting, orphan_temp_files, other_entries, libraries) for the files under
    `start` (default `base`). ready/waiting are item groups, sorted by path.

    An item is the files in one folder that share a name before the extension (a video and its
    .txt, a photo and its raw file or .xmp), or an empty folder. Paths are kept relative to `base`:
    that is how they are laid out on a disc. The VM downloads into the top of `base`, so only there
    are hidden names skipped and download temp files (.part, .temp.mp4 ...) recognized; inside
    subfolders everything is content. Photo libraries are skipped whole, wherever they are."""
    base = Path(base)
    start = Path(start) if start else base
    if not start.is_dir():
        sys.exit(f"Folder not found: {start}")
    try:
        os.listdir(start)
    except PermissionError:
        sys.exit(f"macOS won't let bluray.py read {start}. Allow it in System Settings > Privacy & Security "
                 "> Files and Folders (Blu-ray Archiver), then check again.")
    busy = open_files(start, recursive)
    by_key, other, temps_all, libraries = {}, [], [], []
    for root, dirs, names in os.walk(start):
        root = Path(root)
        rel_root = root.relative_to(base)
        top = root == base
        for d in list(dirs):
            if LIBRARY_RE.search(d) and not (root / d).is_symlink():
                libraries.append(str(rel_root / d))
                dirs.remove(d)
            elif (top and d.startswith(".")) or (root / d).is_symlink():
                if (root / d).is_symlink():
                    other.append(str(rel_root / d))
                dirs.remove(d)
        if not recursive:
            dirs[:] = []
        dirs.sort()
        names = sorted(n for n in names if n not in JUNK and not (top and n.startswith(".")))
        temps = [n for n in names if top and TEMP_RE.search(n)]
        temps_all += [(rel_root, n) for n in temps]
        for n in names:
            if n in temps:
                continue
            p = root / n
            if p.is_symlink() or not p.is_file():
                other.append(str(rel_root / n))
                continue
            st = p.stat()
            stem = os.path.splitext(n)[0]
            g = by_key.setdefault(("files", rel_root / stem),
                                  {"files": [], "temps": [t for t in temps if t.startswith(stem + ".")]})
            g["files"].append({"path": p, "rel": rel_root / n, "bytes": st.st_size, "mtime": st.st_mtime, "dir": False})
        # An empty folder is an item too, except one directly in the queue: staging keeps those
        # (Pictures, Screenshots …) as places for new files, so they aren't content of their own.
        if root not in (base, start) and not names and not dirs and recursive and len(rel_root.parts) > 1:
            by_key[("dir", rel_root)] = {"temps": [], "files": [{"path": root, "rel": rel_root, "bytes": 0,
                                                                 "mtime": root.stat().st_mtime, "dir": True}]}
    now = time.time()
    ready, waiting = [], []
    for (_kind, key), item in by_key.items():
        files = sorted(item["files"], key=lambda f: f["rel"].name.casefold())
        why = []
        if item["temps"]:
            why.append("download in progress")
        if busy and any(os.path.realpath(f["path"]) in busy for f in files if not f["dir"]):
            why.append("open by another process")
        age = now - max(f["mtime"] for f in files)
        if age < settle_min * 60:
            why.append(f"changed {int(age // 60)}m{int(age % 60):02d}s ago")
        g = {"stem": key.as_posix(), "sort": tuple(part.casefold() for part in key.parts), "files": files, "why": why,
             "bytes": sum(f["bytes"] for f in files),
             "blocks": sum(-(-f["bytes"] // BLOCK) + PER_FILE_BLOCKS for f in files)}
        (waiting if why else ready).append(g)
    ready.sort(key=order)
    waiting.sort(key=order)
    orphans = [(r / t).as_posix() for r, t in temps_all
               if not any(kind == "files" and t.startswith(k.name + ".") and k.parent == r for kind, k in by_key)]
    return ready, waiting, orphans, other, sorted(libraries, key=str.casefold)


def quick_size(folder, settle_min):
    """A fast estimate of what is ready in a folder, for the app's suggestions: the same files
    scan_queue takes, but no lsof, no pairing and no hdiutil, so it can be off by a few files."""
    folder = Path(folder)
    out = {"files": 0, "bytes": 0, "blocks": FIXED_BLOCKS, "waiting": 0, "libraries": []}
    now = time.time()
    os.listdir(folder)                                   # PermissionError if macOS says no
    for root, dirs, names in os.walk(folder):
        top = Path(root) == folder
        for d in list(dirs):
            if LIBRARY_RE.search(d):
                out["libraries"].append(os.path.relpath(os.path.join(root, d), folder))
                dirs.remove(d)
            elif (top and d.startswith(".")) or os.path.islink(os.path.join(root, d)):
                dirs.remove(d)
        for n in names:
            if n in JUNK or (top and (n.startswith(".") or TEMP_RE.search(n))):
                continue
            try:
                st = os.lstat(os.path.join(root, n))
            except OSError:
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            if now - st.st_mtime < settle_min * 60:
                out["waiting"] += 1
                continue
            out["files"] += 1
            out["bytes"] += st.st_size
            out["blocks"] += -(-st.st_size // BLOCK) + PER_FILE_BLOCKS
    out["libraries"].sort(key=str.casefold)
    return out


def largest_prefix(items, limit, sizer, label=""):
    """How many items from the front of `items` fit within `limit` blocks, and their exact size.

    Starts from the block estimate, then gallops and bisects on hdiutil measurements, so a disc of
    thousands of small files still takes only a few measurements. Anything already linked in the
    sizer (a disc folder's current contents) counts too."""
    linked, sizes = 0, {0: 0}

    def measure(n):
        nonlocal linked
        if n and label:
            progress(f"{label}: trying {n:,} of {len(items):,} items")
        while linked < n:
            sizer.add(items[linked])
            linked += 1
        while linked > n:
            linked -= 1
            sizer.remove(items[linked])
        if n:
            sizes[n] = sizer.blocks()
        return sizes[n]

    est, n = FIXED_BLOCKS, 0
    while n < len(items) and est + items[n]["blocks"] <= limit:
        est += items[n]["blocks"]
        n += 1
    n = max(n, 1)
    lo, hi = 0, len(items) + 1          # items[:lo] is known to fit; items[:hi] is known not to (or untested)
    if measure(n) <= limit:
        lo, step = n, max(1, n // 64)
        while lo < len(items):          # gallop forward while it still fits
            probe = min(len(items), lo + step)
            if measure(probe) <= limit:
                lo, step = probe, step * 2
            else:
                hi = probe
                break
    else:
        hi = n
    while hi - lo > 1 and lo < len(items):
        mid = (lo + hi) // 2
        if measure(mid) <= limit:
            lo = mid
        else:
            hi = mid
    size = sizes[lo] if lo in sizes else measure(lo)
    measure(0)
    return lo, size


def plan_discs(ready, cap_blocks, margin_blocks, sizer):
    """Split ready items, in order, into discs by their exact on-disc size. Only the last disc can
    be partial; the first item that doesn't fit starts the next disc."""
    limit = cap_blocks - margin_blocks
    queue = [g for g in ready if g["blocks"] + FIXED_BLOCKS <= limit]
    oversize = [g for g in ready if g["blocks"] + FIXED_BLOCKS > limit]
    parts = []
    while queue:
        n, size = largest_prefix(queue, limit, sizer, f"Measuring disc {len(parts) + 1}")
        sizer.clear()
        if n == 0:                                        # one item that is bigger than a disc
            oversize.append(queue.pop(0))
            continue
        cur = queue[:n]
        del queue[:n]
        parts.append({"groups": cur, "blocks": size, "full": bool(queue)})
    return parts, oversize


def folder_names(dest, prefix, date):
    """SharedVM-YYYY-MM-DD, then -Part2, -Part3 ... skipping names already used here or in Burned/."""
    n = 1
    while True:
        name = f"{prefix}-{date}" + ("" if n == 1 else f"-Part{n}")
        if not (dest / name).exists() and not (dest / BURNED / name).exists():
            yield name
        n += 1


def staged_folders(dest, prefix, cap=None):
    pat = re.compile(rf"^{re.escape(prefix)}-\d{{4}}-\d{{2}}-\d{{2}}(-Part\d+)?$")
    out, fails = [], failed_burns()
    for p in sorted(dest.iterdir()) if dest.is_dir() else []:
        if p.is_dir() and pat.match(p.name):
            progress(f"Measuring {p.name}…")
            files, empty, _ = tree_files(p)
            s = {"folder": str(p), "name": p.name, "files": len(files),
                 "bytes": sum(f.stat().st_size for f in files), "blocks": image_blocks(p),
                 "subfolders": sorted({x.relative_to(p).parts[0] for x in files + empty
                                       if len(x.relative_to(p).parts) > 1 or x in empty}, key=str.casefold)}
            if cap:
                s["fill_pct"] = round(100 * s["blocks"] / cap, 1)
                s["fits"] = s["blocks"] <= cap
            if p.name in fails:
                s["failed"] = with_advice(fails[p.name])
            out.append(s)
    return out


def part_entries(groups):
    """One row per item, for the app's list of what goes on a disc."""
    rows = []
    for g in groups:
        real = [f for f in g["files"] if not f["dir"]]
        main = max(real, key=lambda f: f["bytes"]) if real else g["files"][0]
        rows.append({"name": g["stem"], "dir": not real, "files": len(real), "bytes": g["bytes"],
                     "path": str(main["path"]),
                     "kinds": sorted({f["rel"].suffix.lower() for f in real if f["rel"].suffix})})
    return rows


def part_summary(name, part, cap):
    groups = part["groups"]
    return {"folder": name, "items": len(groups),
            "files": sum(len([f for f in g["files"] if not f["dir"]]) for g in groups),
            "bytes": sum(g["bytes"] for g in groups),
            "blocks": part["blocks"], "fill_pct": round(100 * part["blocks"] / cap, 1),
            "full": part["full"], "first": groups[0]["stem"], "last": groups[-1]["stem"],
            "subfolders": sorted({g["files"][0]["rel"].parts[0] for g in groups
                                  if len(g["files"][0]["rel"].parts) > 1 or g["files"][0]["dir"]},
                                 key=str.casefold)}


def plan_text(cap, cap_src, margin, ready, summaries, waiting, oversize, orphans=(), other=(), libraries=()):
    n_files = sum(len([f for f in g["files"] if not f["dir"]]) for g in ready)
    lines = [f"Disc size: {fmt((cap - margin) * BLOCK)} usable, sized for {cap_src}.",
             f"Ready: {len(ready)} items ({n_files} files), {fmt(sum(g['bytes'] for g in ready))}."]
    for i, s in enumerate(summaries, 1):
        state = "full" if s["full"] else "not full: stays in the queue unless you include it"
        lines += ["", f"Disc {i}: {s['folder']}  ({s['fill_pct']}% of disc, {state})",
                  f"   {s['items']} items, {s['files']} files, {fmt(s['bytes'])}",
                  f"   from {short(s['first'])}",
                  f"   to   {short(s['last'])}"]
        if s["subfolders"]:
            lines.append(f"   with folders: {short(', '.join(s['subfolders']), 60)} (paths kept)")
    if not summaries:
        lines += ["", "Nothing is ready to go on a disc."]
    if waiting:
        lines += ["", f"Not ready yet (still downloading, or just changed): {len(waiting)} item(s)"]
        lines += [f"   {short(g['stem'])}  ({', '.join(g['why'])})" for g in waiting[:5]]
        if len(waiting) > 5:
            lines.append(f"   … and {len(waiting) - 5} more")
    for g in oversize:
        lines.append(f"TOO BIG for one disc, left out: {short(g['stem'])} ({fmt(g['bytes'])})")
    for t in orphans:
        lines.append(f"Download in progress (temp file): {short(t, 60)}")
    for o in other:
        lines.append(f"Ignored (an alias or not a regular file): {short(o, 60)}")
    for lib in libraries:
        lines.append(f"Left alone (a photo library, kept whole by its app): {short(lib, 60)}")
    return "\n".join(lines)


def print_part(s):
    tail = "" if s["full"] else "   (partial disc)"
    print(f"  {s['folder']}: {s['items']} items / {s['files']} files, {fmt(s['bytes'])}, "
          f"{s['fill_pct']}% of disc{tail}")
    print(f"      first: {s['first']}\n      last:  {s['last']}")


def plan_all(args):
    """Scan the queue and plan every disc. Returns everything the plan, preview and stage commands need."""
    drive, _ = drive_or_busy()
    cap, cap_src = resolve_capacity(args, drive)
    margin = args.margin_mb * (1 << 20) // BLOCK
    progress(f"Looking through {args.queue.name}…")
    ready, waiting, orphans, other, libraries = scan_queue(args.queue, args.settle)
    progress(f"Found {len(ready):,} ready items. Measuring disc 1…")
    with Sizer(args.dest) as sz:
        parts, oversize = plan_discs(ready, cap, margin, sz)
    return {"drive": drive, "cap": cap, "cap_src": cap_src, "margin": margin, "ready": ready,
            "waiting": waiting, "orphans": orphans, "other": other, "libraries": libraries,
            "parts": parts, "oversize": oversize}


# ---------------------------------------------------------------- moving

class MoveLog:
    def __init__(self, action):
        self.path = LOG_DIR / f"{dt.datetime.now():%Y-%m-%d_%H%M%S}-{action}.tsv"
        self.f = None

    def move(self, src, dst):
        if dst.exists() or dst.is_symlink():
            sys.exit(f"Refusing to overwrite {dst}  (log so far: {self.path})")
        dst.parent.mkdir(parents=True, exist_ok=True)
        flags = os.lstat(src).st_flags
        locked = flags & stat.UF_IMMUTABLE              # Finder's "Locked": can't be moved as it is
        if locked:
            os.chflags(src, flags & ~stat.UF_IMMUTABLE)
        try:
            try:
                os.rename(src, dst)                    # same volume: instant
            except OSError as e:
                if e.errno != errno.EXDEV:
                    raise
                shutil.move(str(src), str(dst))        # different volume: copy, then delete
        except BaseException:
            if locked and os.path.lexists(src):
                os.chflags(src, flags)                 # move failed: lock it again where it was
            raise
        if locked:
            os.chflags(dst, flags)                     # locked again at its new place, as Finder does
        if self.f is None:
            LOG_DIR.mkdir(exist_ok=True)
            self.f = open(self.path, "a")
        self.f.write(f"{src}\t{dst}\n")
        self.f.flush()


def move_group(log, g, folder, source_root, keep_depth, keep=frozenset()):
    """Move one item into a disc folder at its disc path, then tidy the folders it left empty."""
    for f in g["files"]:
        log.move(f["path"], folder / f["rel"])
    prune(g["files"][0]["path"].parent, source_root, keep_depth, keep)


def move_group_back(log, g, folder):
    for f in g["files"]:
        f["path"].parent.mkdir(parents=True, exist_ok=True)
        log.move(folder / f["rel"], f["path"])
    prune((folder / g["files"][0]["rel"]).parent, folder)


def remove_if_empty(folder):
    """Delete a folder tree that holds nothing but empty folders and Finder metadata."""
    if not folder.is_dir():
        return
    for root, dirs, names in os.walk(folder, topdown=False):
        if any(n not in JUNK for n in names):
            return
        for n in names:
            Path(root, n).unlink()
        try:
            Path(root).rmdir()
        except OSError:
            return


# ---------------------------------------------------------------- preview folder

def preview_strays(out):
    """Real files inside the preview folder, which should hold only aliases. Empty = safe to rebuild."""
    stray = []
    if out.is_dir():
        for root, _dirs, files in os.walk(out):
            for n in files:
                p = Path(root, n)
                if not (p.is_symlink() or n in JUNK or (n == SUMMARY and Path(root) == out)):
                    stray.append(p)
    return stray


def clear_preview(out):
    """Delete an old preview (aliases, Summary.txt, empty folders). Returns False, touching nothing,
    if it holds real files."""
    if not out.is_dir():
        return True
    if preview_strays(out):
        return False
    for root, dirs, files in os.walk(out, topdown=False):
        for n in files + dirs:
            p = Path(root, n)
            if p.is_symlink() or not p.is_dir():
                p.unlink()
            else:
                p.rmdir()
    out.rmdir()
    return True


def link_items(groups, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for g in groups:
        for f in g["files"]:
            dst = folder / f["rel"]
            if f["dir"]:
                dst.mkdir(parents=True, exist_ok=True)
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(f["path"], dst)


# ---------------------------------------------------------------- commands

def cmd_status(args):
    P = plan_all(args)
    drive, cap, cap_src, margin, parts = P["drive"], P["cap"], P["cap_src"], P["margin"], P["parts"]
    ready, waiting = P["ready"], P["waiting"]
    staged = staged_folders(args.dest, args.prefix, cap)
    burned = args.dest / BURNED
    report = {"drive": drive, "capacity_blocks": cap, "capacity_source": cap_src, "margin_blocks": margin,
              "queue": str(args.queue), "ready_items": len(ready),
              "ready_files": sum(len([f for f in g["files"] if not f["dir"]]) for g in ready),
              "ready_bytes": sum(g["bytes"] for g in ready),
              "full_discs_in_queue": sum(p["full"] for p in parts),
              "waiting": [{"item": g["stem"], "why": g["why"]} for g in waiting],
              "orphan_temp_files": P["orphans"], "other_entries": P["other"], "libraries": P["libraries"],
              "too_big_for_disc": [g["stem"] for g in P["oversize"]],
              "next_folder": next(folder_names(args.dest, args.prefix, args.date)),
              "staged": staged,
              "burned": sorted(p.name for p in burned.iterdir() if p.is_dir()) if burned.is_dir() else []}
    if args.json:
        print(json.dumps(report, indent=1, default=str))
        return
    if not drive["present"]:
        print(f"Drive     not found{': ' + drive['error'] if drive.get('error') else ''}")
    else:
        print(f"Drive     {drive['name']} ({drive['bus']}, macOS support level: {drive['support']})")
        disc = drive["media"] or "unknown"
        if drive["free_blocks"] is not None:
            disc += (f", {', '.join(drive['writability']) or '?'}, {drive['free_blocks']:,} blocks free "
                     f"({fmt(drive['free_blocks'] * BLOCK)}); write speeds {drive['speeds']}")
        print(f"Disc      {disc}")
    print(f"Capacity  {cap - margin:,} usable blocks per disc ({fmt((cap - margin) * BLOCK)}, "
          f"{args.margin_mb} MB margin), sized for {cap_src}")
    print(f"Queue     {args.queue}: {report['ready_items']} ready items, {report['ready_files']} files, "
          f"{fmt(report['ready_bytes'])}")
    last = parts[-1] if parts and not parts[-1]["full"] else None
    print(f"          = {report['full_discs_in_queue']} full disc(s)"
          + (f" + {100 * last['blocks'] / cap:.0f}% of another" if last else ""))
    for g in waiting:
        print(f"  waiting   {g['stem']}  ({', '.join(g['why'])})")
    for t in P["orphans"]:
        print(f"  temp file {t}")
    for g in P["oversize"]:
        print(f"  TOO BIG   {g['stem']} ({fmt(g['bytes'])}) is larger than one disc; handle by hand")
    for o in P["other"]:
        print(f"  ignored   {o} (an alias or not a regular file)")
    for lib in P["libraries"]:
        print(f"  left alone {lib} (a photo library, kept whole by its app)")
    print(f"Next      {report['next_folder']}")
    for s in staged:
        print(f"To burn   {s['name']}: {s['files']} files, {fmt(s['bytes'])}, {s['fill_pct']}% of disc"
              + ("" if s["fits"] else "  DOES NOT FIT"))
    if report["burned"]:
        print(f"Burned    {len(report['burned'])} folder(s) in {burned}")


def cmd_plan(args):
    P = plan_all(args)
    names = folder_names(args.dest, args.prefix, args.date)
    summaries = [part_summary(next(names), p, P["cap"]) for p in P["parts"]]
    text = plan_text(P["cap"], P["cap_src"], P["margin"], P["ready"], summaries, P["waiting"],
                     P["oversize"], P["orphans"], P["other"], P["libraries"])
    if args.json:
        if args.items:
            for s, p in zip(summaries, P["parts"]):
                s["entries"] = part_entries(p["groups"])
        ready = P["ready"]
        print(json.dumps({"capacity_blocks": P["cap"], "capacity_source": P["cap_src"], "margin_blocks": P["margin"],
                          "queue": str(args.queue), "drive": P["drive"], "parts": summaries,
                          "full_parts": sum(s["full"] for s in summaries),
                          "ready_items": len(ready),
                          "ready_files": sum(len([f for f in g["files"] if not f["dir"]]) for g in ready),
                          "ready_bytes": sum(g["bytes"] for g in ready),
                          "waiting": [g["stem"] for g in P["waiting"]],
                          "waiting_detail": [{"item": g["stem"], "why": g["why"]} for g in P["waiting"]],
                          "too_big_for_disc": [g["stem"] for g in P["oversize"]],
                          "orphans": P["orphans"], "other": P["other"], "libraries": P["libraries"],
                          "removes_empty_folders": keep_rule(args.queue)[0] == 0, "text": text},
                         indent=None if args.items else 1))
    else:
        print(text)


def cmd_preview(args):
    out = args.dest / PREVIEW
    stray = preview_strays(out)
    if stray:
        sys.exit(f"{out} holds real files, not just aliases, so it was left alone:\n  "
                 + "\n  ".join(str(p) for p in stray[:10])
                 + "\nMove them back where they belong (for example SharedVM), then preview again.")
    P = plan_all(args)
    progress("Making the aliases…")
    clear_preview(out)
    out.mkdir()
    names = folder_names(args.dest, args.prefix, args.date)
    summaries = []
    for i, p in enumerate(P["parts"], 1):
        s = part_summary(next(names), p, P["cap"])
        summaries.append(s)
        tag = f"{s['fill_pct']:.0f}% full" if s["full"] else f"{s['fill_pct']:.0f}%, not full yet"
        link_items(p["groups"], out / f"Disc {i} - {s['folder']} ({tag})")
    if P["waiting"]:
        link_items(P["waiting"], out / "Not ready - still downloading")
    if P["oversize"]:
        link_items(P["oversize"], out / "Too big for one disc")
    text = plan_text(P["cap"], P["cap_src"], P["margin"], P["ready"], summaries, P["waiting"],
                     P["oversize"], P["orphans"], P["other"], P["libraries"])
    listing = [f"Blu-ray preview, {dt.datetime.now():%Y-%m-%d %H:%M}", f"Queue: {args.queue}", "", text]
    for s, p in zip(summaries, P["parts"]):
        listing += ["", f"== {s['folder']} ==", *[g["stem"] + ("/" if g["files"][0]["dir"] else "")
                                                  for g in p["groups"]]]
    (out / SUMMARY).write_text("\n".join(listing) + "\n")
    text += f"\n\nPreview: {out}\n(aliases only; nothing was moved)"
    if args.json:
        print(json.dumps({"preview": str(out), "parts": summaries, "text": text}, indent=1))
    else:
        print(text)


def cmd_stage(args):
    P = plan_all(args)
    cap, margin = P["cap"], P["margin"]
    limit = cap - margin
    chosen = [p for p in P["parts"] if p["full"] or args.include_partial]
    if args.max_parts:
        chosen = chosen[:args.max_parts]
    if not chosen:
        left = P["parts"][0] if P["parts"] else None
        print("Nothing staged: " + (f"the ready files fill only {100 * left['blocks'] / cap:.0f}% of a disc "
                                    "(include the partial disc to make it anyway)." if left
                                    else "no finished files are waiting in the queue."), file=sys.stderr)
        sys.exit(2)                                       # documented: 2 = the queue doesn't fill a disc yet
    names = folder_names(args.dest, args.prefix, args.date)
    keep_depth, keep = keep_rule(args.queue)
    log = MoveLog("stage")
    lines, folders = [f"Disc size: {fmt(limit * BLOCK)} usable, sized for {P['cap_src']}."], []
    for p in chosen:
        folder = args.dest / next(names)
        folder.mkdir()
        kept = []
        for i, g in enumerate(p["groups"]):
            if i % 250 == 0:
                progress(f"Moving files into {folder.name}: {i:,} of {len(p['groups']):,} items")
            if not all(f["path"].exists() for f in g["files"]):
                lines.append(f"  skipped {short(g['stem'])}: it disappeared from the queue")
                continue
            move_group(log, g, folder, args.queue, keep_depth, keep)
            kept.append(g)
        p["groups"] = kept
        progress(f"Checking the size of {folder.name}…")
        actual = image_blocks(folder)
        while actual > limit and p["groups"]:          # can't normally happen: the plan used the same measure
            g = p["groups"].pop()
            lines.append(f"  trimmed {short(g['stem'])} (disc would be {actual:,} > {limit:,} blocks)")
            move_group_back(log, g, folder)
            actual = image_blocks(folder)
        if not p["groups"]:
            remove_if_empty(folder)
            continue
        p["blocks"] = actual
        s = part_summary(folder.name, p, cap)
        folders.append(str(folder))
        lines += [f"{folder.name}: {s['items']} items, {s['files']} files, {fmt(s['bytes'])}, "
                  f"{s['fill_pct']}% of disc" + ("" if s["full"] else " (partial disc)"),
                  f"   from {short(s['first'])}", f"   to   {short(s['last'])}"]
        if s["subfolders"]:
            lines.append(f"   with folders: {short(', '.join(s['subfolders']), 60)} (paths kept)")
    progress("Checking what is left in the queue…")
    ready, waiting, *_ = scan_queue(args.queue, args.settle)
    lines.append(f"Left in the queue: {len(ready)} ready items ({fmt(sum(g['bytes'] for g in ready))}), "
                 f"{len(waiting)} still downloading.")
    if (args.dest / PREVIEW).exists():
        lines.append("Old preview removed." if clear_preview(args.dest / PREVIEW)
                     else f"Note: {args.dest / PREVIEW} holds real files; it was left alone.")
    lines.append(f"Move log: {log.path}")
    text = "\n".join(lines)
    if args.json:
        print(json.dumps({"folders": folders, "text": text}, indent=1))
    else:
        print(text)
        print("Next: burn each folder with the Burn Disc app (4x), or Finder > Burn at 4x, "
              f"or {Path(sys.argv[0]).name} burn <folder>")
    if not folders:
        sys.exit("No disc folders were made: the planned files disappeared from the queue.")


def cmd_add(args):
    drive, _ = drive_or_busy()
    cap, cap_src = resolve_capacity(args, drive)
    limit = cap - args.margin_mb * (1 << 20) // BLOCK
    queue = args.queue.resolve()
    if args.to:
        target = Path(args.to).expanduser().resolve()
        if not target.is_dir():
            sys.exit(f"Not a folder: {target}")
        for bad, why in ((args.dest / BURNED, "is already burned"), (args.dest / PREVIEW, "is the preview"),
                         (args.queue, "is the download queue")):
            if is_within(target, bad):
                sys.exit(f"{target.name} {why}; pick a disc folder that is waiting to be burned.")
    else:
        target = args.dest / next(folder_names(args.dest, args.prefix, args.date))
    # Each request is one scan: (base the disc paths are relative to, where to look, recursive) -> wanted keys
    notes, scans = [], {}
    for raw in args.files:
        p = Path(os.path.realpath(Path(raw).expanduser()))      # aliases from the preview resolve to the file
        if not p.exists():
            notes.append(f"not found: {raw}")
        elif target.exists() and is_within(p, target):
            notes.append(f"already in {target.name}: {p.name}")
        elif p == queue:
            notes.append("skipped the whole queue (use Make Disc Folders for that)")
        elif p.is_dir():
            base = queue if is_within(p, queue) else p.parent
            scans.setdefault((base, p, True), set()).add(None)  # None = everything under it
        else:
            base = queue if is_within(p, queue) else p.parent
            rel = p.relative_to(base)
            scans.setdefault((base, p.parent, False), set()).add((rel.parent / os.path.splitext(rel.name)[0]).as_posix())
    groups, sources = [], {}
    for (base, start, recursive), wanted in scans.items():
        ready, waiting, *_ = scan_queue(base, args.settle, start=start, recursive=recursive)
        by_stem = {g["stem"]: g for g in ready}
        busy = {g["stem"]: g for g in waiting}
        if None in wanted:
            picked = ready
            notes += [f"not finished yet, skipped: {short(g['stem'])}" for g in waiting]
        else:
            picked = []
            for stem in sorted(wanted):
                if stem in by_stem:
                    picked.append(by_stem[stem])
                elif stem in busy:
                    notes.append(f"not finished yet, skipped: {short(stem)} ({', '.join(busy[stem]['why'])})")
                else:
                    notes.append(f"skipped (temporary or unfinished file): {short(stem)}")
        rule = keep_rule(queue) if base == queue else (0, frozenset())
        for g in picked:
            sources[id(g)] = (base, rule)
        groups += picked
    progress(f"Measuring what fits in {target.name}…")
    groups.sort(key=order)
    taken, unique_groups = set(), []
    for g in groups:
        rels = {f["rel"].as_posix() for f in g["files"]}
        if rels & taken or any((target / r).exists() for r in rels):
            notes.append(f"the same path is already in {target.name}: {short(g['stem'])}")
            continue
        taken |= rels
        unique_groups.append(g)
    with Sizer(args.dest) as sz:
        if target.is_dir():
            files, empty, _ = tree_files(target)
            sz.add({"files": [{"path": f, "rel": f.relative_to(target), "dir": False} for f in files]
                    + [{"path": d, "rel": d.relative_to(target), "dir": True} for d in empty]})
        n, _ = largest_prefix(unique_groups, limit, sz, f"Measuring {target.name}") if unique_groups else (0, 0)
    fits, too_big = unique_groups[:n], unique_groups[n:]
    if not fits:
        sys.exit("Nothing added to " + target.name + ".\n" + "\n".join(
            notes + [f"doesn't fit, left where it was: {short(g['stem'])}" for g in too_big[:10]]))
    target.mkdir(exist_ok=True)
    log = MoveLog("add")
    progress(f"Moving {len(fits):,} item(s) into {target.name}…")
    for g in fits:
        base, (keep_depth, keep) = sources[id(g)]
        move_group(log, g, target, base, keep_depth, keep)
    size = image_blocks(target)
    n_files = sum(len([f for f in g["files"] if not f["dir"]]) for g in fits)
    lines = [f"Added {len(fits)} item(s) ({n_files} files, {fmt(sum(g['bytes'] for g in fits))}) to {target.name}.",
             f"{target.name} is now {100 * size / cap:.1f}% of a disc (sized for {cap_src})."]
    if too_big:
        lines.append(f"{len(too_big)} item(s) didn't fit and were left where they were, starting with "
                     f"{short(too_big[0]['stem'])}.")
    lines += notes[:20]
    lines.append(f"Move log: {log.path}")
    text = "\n".join(lines)
    print(json.dumps({"folder": str(target), "added": len(fits), "text": text}, indent=1) if args.json else text)


def drive_or_busy():
    """The drive's status, unless a burn is running: then the drive is left alone and reported busy."""
    burns = burning()
    if burns:
        return {"present": True, "busy": True, "name": None, "media": None, "blank": False,
                "free_blocks": None, "used_blocks": None, "writability": [], "speeds": None}, burns
    return drive_status(), burns


def cmd_drive(args):
    drive, burns = drive_or_busy()
    cap, cap_src = resolve_capacity(args, drive)
    report = {"drive": drive, "burning": burns, "capacity_blocks": cap, "capacity_source": cap_src,
              "margin_blocks": args.margin_mb * (1 << 20) // BLOCK}
    if args.json:
        print(json.dumps(report, indent=1))
    elif drive.get("busy"):
        print("Drive     busy: " + ", ".join(f"burning {Path(b['folder']).name} at {b['speed']}x for "
                                           f"{b['elapsed_s'] // 60} min" for b in burns))
    elif not drive["present"]:
        print(f"Drive     not found{': ' + drive['error'] if drive.get('error') else ''}")
    else:
        print(f"Drive     {drive['name']}\nDisc      {drive['media'] or 'none'}"
              + (f", {fmt(drive['free_blocks'] * BLOCK)} free" if drive.get("free_blocks") else "")
              + ("" if drive["blank"] else " (not blank)") + f"\nSized for {cap_src}")


def cmd_sources(args):
    """What is waiting to be archived in each folder the app offers: SharedVM, Pictures, and the
    folder being split now if it is another one. A quick estimate (no hdiutil), for suggestions."""
    drive, _ = drive_or_busy()
    cap, cap_src = resolve_capacity(args, drive)
    limit = cap - args.margin_mb * (1 << 20) // BLOCK
    rows, seen = [], set()
    for kind, path in (("SharedVM", default_queue()), ("Pictures", pictures_dir()), ("other", args.queue)):
        key = os.path.realpath(path)
        if key in seen:
            continue
        seen.add(key)
        s = {"name": path.name, "kind": kind, "path": str(path), "current": key == os.path.realpath(args.queue),
             "exists": path.is_dir(), "files": 0, "bytes": 0, "waiting": 0, "libraries": [], "discs": 0.0,
             "full_discs": 0, "removes_empty_folders": keep_rule(path)[0] == 0}
        if s["exists"]:
            try:
                q = quick_size(path, args.settle)
                s.update(files=q["files"], bytes=q["bytes"], waiting=q["waiting"], libraries=q["libraries"])
                if q["files"]:
                    s["discs"] = round(q["blocks"] / limit, 2)
                    s["full_discs"] = q["blocks"] // limit
            except PermissionError:
                s["error"] = "macOS won't let the app read it (Privacy & Security > Files and Folders)"
        rows.append(s)
    if args.json:
        print(json.dumps({"capacity_blocks": cap, "capacity_source": cap_src, "sources": rows}, indent=1))
        return
    print(f"Sized for {cap_src} ({fmt(limit * BLOCK)} usable); estimates, before exact measuring.")
    for s in rows:
        mark = "→" if s["current"] else " "
        if not s["exists"] or s.get("error"):
            print(f"{mark} {s['name']:<10} {s.get('error') or 'not found'}  ({s['path']})")
            continue
        print(f"{mark} {s['name']:<10} {s['files']:,} files, {fmt(s['bytes'])} = about {s['discs']:.1f} discs"
              f" ({s['full_discs']} full)  ({s['path']})")
        for lib in s["libraries"]:
            print(f"             left alone: {lib}")
        if s["waiting"]:
            print(f"             {s['waiting']} file(s) changed in the last {args.settle:g} min wait for later")


def cmd_folders(args):
    drive, burns = drive_or_busy()
    cap, cap_src = resolve_capacity(args, drive)
    staged = staged_folders(args.dest, args.prefix, cap)
    burned_dir = args.dest / BURNED
    burned = sorted(({"folder": str(p), "name": p.name, "mtime": p.stat().st_mtime}
                     for p in (burned_dir.iterdir() if burned_dir.is_dir() else []) if p.is_dir()),
                    key=lambda b: -b["mtime"])
    report = {"dest": str(args.dest), "queue": str(args.queue), "capacity_source": cap_src,
              "capacity_blocks": cap, "next_folder": next(folder_names(args.dest, args.prefix, args.date)),
              "folders": staged, "burned": burned, "burned_dir": str(burned_dir), "burning": burns}
    if args.json:
        print(json.dumps(report, indent=1))
        return
    if not staged:
        print(f"No disc folders waiting to be burned in {args.dest}.")
    for s in staged:
        print(f"{s['name']}: {s['files']} files, {fmt(s['bytes'])}, {s['fill_pct']}% of disc"
              + ("" if s["fits"] else "  DOES NOT FIT"))


FAILED_BURNS = LOG_DIR / "failed-burns.json"


def failed_burns():
    """Burns that failed, by folder name: kept until that folder burns and verifies."""
    try:
        return json.loads(FAILED_BURNS.read_text())
    except (OSError, ValueError):
        return {}


RECORDING_LOG = Path(os.environ.get("BLURAY_RECORDING_LOG") or Path.home() / "Library/Logs/DiscRecording.log")


def drive_said():
    """What the drive itself reported for the burn that just ended, from the end of macOS's disc
    recording log: {"phase": "burn" or "verify", "code": "3/73/03", "words": ...}, or {} if the
    log has no error after its last "Burn started". Tests with a fake drive don't read the real log."""
    if os.environ.get("BLURAY_FAKE_DRIVE") and not os.environ.get("BLURAY_RECORDING_LOG"):
        return {}
    try:
        with open(RECORDING_LOG, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 8000))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return {}
    tail = tail[max(0, tail.rfind(": Burn started,")):]
    m = re.findall(r": (Burn|Verify) sense: (\d+/[0-9A-Fa-f]+/[0-9A-Fa-f]+)[ \t]*([^\n]*)", tail)
    if m:
        phase, code, words = m[-1]
        return {"phase": phase.lower(), "code": code.upper(), "words": words.strip(" ,")}
    if ": Verify failed" in tail:
        return {"phase": "verify", "code": "", "words": "Verify failed"}
    if "0x80020022" in tail:
        return {"phase": "burn", "code": "", "words": "the drive stopped answering"}
    return {}


def failure_kind(f):
    """Which of the four ways a burn fails (docs/Burn Troubleshooting.md): calibration (nothing
    written), midburn (disc spoiled), verify (written, unreadable), gone (drive left the bus)."""
    code, said = f.get("code") or "", (f.get("said") or "").lower()
    if f.get("phase") == "verify" or "verify" in said or "verifying" in said:
        return "verify"
    if code.startswith("3/73") or "power calibration" in said:
        return "calibration"
    if code:
        return "midburn"
    if "stopped answering" in said or "communication" in said or "respond" in said:
        return "gone"
    return "unknown"


CHARGER = "5V cable: in a wall charger, not in a port on the Mac."
DATA_CABLE = "Data cable: the USB-C end straight into the Mac, the Type-A end left unplugged."
CHART = Path(__file__).resolve().parent / "docs" / "Burn Troubleshooting.md"


def burn_advice(f, speeds=None):
    """The checklist for the next attempt after failed burn `f` (an entry of failed-burns.json):
    {"title", "steps", "speed", "image", "count", "kind", "chart"}. It follows the decision chart in
    docs/Burn Troubleshooting.md, and from the second failure in a row adds the hardware checks."""
    hist = f.get("history") or [f]
    n, kind, method = len(hist), failure_kind(f), f.get("method", "folder")
    have = [x.strip().rstrip("x") for x in (speeds or "1x, 2x, 4x").split(",") if x.strip()]
    def pick(*want):                                   # the first of these speeds the disc offers
        return next((w for w in want if w in have), have[0] if have else "4")
    slower = {"6": "4", "max": "4", "4": "2", "2": "1", "1": "1"}.get(str(f.get("speed")), "2")
    what = " ".join(x for x in (f.get("code"), f.get("words")) if x) or f.get("said") or "no reason given"
    same_kind = sum(1 for h in reversed(hist) if failure_kind(h) == kind)
    image, speed, steps = method == "image", pick(slower, "2", "1"), []
    if kind == "calibration":
        title = "The drive could not set its laser power on the disc. Nothing was written."
        steps.append("Leave the same disc in: it is still blank.")
        folder_twice = n >= 2 and all(h.get("method") == "folder" for h in hist[-2:])
        if method == "image":
            image = False
            steps.append("Burn straight from the folder this time: “Build the image first” is off.")
        elif folder_twice:
            image = True
            steps.append("Build the image first this time: the folder has failed twice in a row.")
        else:
            steps.append("Burn the folder again once: this error has cleared by itself before.")
        speed = pick("1", "2")
        steps.append(f"Burn at {speed}x.")
        if n >= 2:
            steps += [CHARGER, DATA_CABLE, "If it fails again, try a different blank disc."]
        if n >= 3:
            steps += ["Let the drive run for 20 minutes with a disc in, then try again.", "Run a lens cleaning disc."]
        if n >= 5:
            steps.append("Test with a DVD-R: if that burns, only the Blu-ray laser is at fault.")
    elif kind == "midburn":
        title = "The drive stopped part way through. This disc is spoiled."
        steps += ["Put in a new blank disc.", CHARGER, "Let the drive rest for 15 minutes.",
                  f"Burn one speed slower: {speed}x."]
        if n >= 2:
            image = method != "image"
            steps += [("Build the image first this time." if image else "Burn straight from the folder this time."),
                      DATA_CABLE]
        if n >= 3:
            steps.append("Run a lens cleaning disc.")
    elif kind == "verify":
        title = "The disc was written but could not be read back. Don’t keep this disc."
        steps += ["Put in a new blank disc.", f"Burn one speed slower: {speed}x."]
        if n >= 2:
            steps += [CHARGER, "Run a lens cleaning disc.", "Try a blank from a different pack."]
    elif kind == "gone":
        title = "The drive stopped answering the Mac."
        speed = pick("4", "2", "1") if str(f.get("speed")) in ("6", "max") else pick(str(f.get("speed")), "4")
        steps += [DATA_CABLE, CHARGER, "Wait until the top bar shows the drive and a blank disc, then Check Again.",
                  f"Burn at {speed}x, never 6x."]
        if n >= 2:
            steps.append("Try the Mac’s other USB-C port.")
    else:
        title = "The burn failed, and the drive gave no error code."
        image = method != "image"
        steps += ["Read the last lines of the Terminal window.", "If anything was written, put in a new blank disc.",
                  ("Build the image first this time." if image else "Burn straight from the folder this time."),
                  f"Burn at {speed}x."]
        if n >= 2:
            steps += [CHARGER, DATA_CABLE]
    if n >= 2 and same_kind < n:
        steps.append("The failures were of different kinds: suspect power first, then the drive.")
    return {"title": title, "what": what, "steps": steps, "speed": speed, "image": image, "count": n,
            "kind": kind, "chart": str(CHART) if CHART.exists() else None}


def advice_text(a):
    """The checklist as plain text, for the Terminal window."""
    times = {1: "once", 2: "twice"}.get(a["count"], f"{a['count']} times in a row")
    return "\n".join([f"WHAT TO TRY NEXT (this folder has failed {times}): {a['title']}",
                      *[f"  [ ] {s}" for s in a["steps"]],
                      *([f"  The full chart: {a['chart']}"] if a.get("chart") else [])])


def with_advice(entry, speeds=None):
    """A failed-burns entry with its checklist attached, for the app; None stays None."""
    return {**entry, "kind": failure_kind(entry), "advice": burn_advice(entry, speeds)} if entry else None


def note_burn(name, failure):
    """Record a failed burn of folder `name`, or (failure None) forget it after a good one. Failures
    in a row are kept (the last 8) under "history", so the advice can tell the second from the first."""
    fails = failed_burns()
    if failure:
        old = fails.get(name) or {}
        past = old.get("history") or ([{k: v for k, v in old.items() if k != "history"}] if old else [])
        failure["history"] = (past + [dict(failure)])[-8:]
        fails[name] = failure
    elif fails.pop(name, None) is None:
        return
    LOG_DIR.mkdir(exist_ok=True)
    FAILED_BURNS.write_text(json.dumps(fails, indent=1) + "\n")


def image_room(folder, iso_blocks, iso_dir):
    """What building the image first costs in disk space: (bytes needed, bytes free, enough?)."""
    need = iso_blocks * BLOCK + (1 << 30)              # the image, and 1 GiB to spare
    free = shutil.disk_usage(Path(iso_dir).expanduser()).free
    return need, free, free >= need


def retry_note(folder, iso_dir, used_iso=False):
    """The disk space that building the image first would take, for the advice after a failed burn."""
    blocks = image_blocks(folder, udf_only=True)
    need, free, ok = image_room(folder, blocks, iso_dir)
    return (f"The image (--iso; 'Build the image first' in the Archiver) needs {fmt(need)} in {iso_dir} (the image and 1 GiB to spare), "
            + (f"and {fmt(free)} is free." if ok else f"but only {fmt(free)} is free: clear space or pass --iso-dir."))


def launch_in_terminal(args, folder):
    """Write a one-off .command file that runs the burn, and open it in Terminal so progress is visible."""
    LOG_DIR.mkdir(exist_ok=True)
    script = LOG_DIR / f"burn-{folder.name}.command"
    cmd = [sys.executable, str(Path(__file__).resolve()), "burn", str(folder), "--speed", str(args.speed),
           "--queue", str(args.queue), "--dest", str(args.dest), "-y"]
    if args.iso:
        cmd.append("--iso")
    if args.verbose:
        cmd.append("--verbose")
    name = folder.name.replace("\\", "\\\\").replace('"', '\\"')
    ok = f'display notification "{name} burned, verified and moved to Burned." with title "Blu-ray" sound name "Glass"'
    bad = f'display notification "{name}: burn FAILED. See the Terminal window; the Archiver suggests a retry." with title "Blu-ray" sound name "Basso"'
    script.write_text(f"""#!/bin/zsh
# One-off launcher written by bluray.py for the Burn Disc app. It deletes itself.
rm -f -- "$0"
printf '\\e]0;Burning %s\\a' {shlex.quote(folder.name)}
{shlex.join(cmd)}
rc=$?
if [ $rc -eq 0 ]; then osascript -e {shlex.quote(ok)}; else osascript -e {shlex.quote(bad)}; fi
echo
echo "You can close this window."
exit $rc
""")
    script.chmod(0o755)
    subprocess.run(["open", "-a", "Terminal", str(script)], check=True)
    return script


def image_facts(folder, iso, need, args):
    """For the Archiver's switch: the image's size and whether there is room to build it."""
    blocks = need if iso else image_blocks(folder, udf_only=True)
    room, free, ok = image_room(folder, blocks, args.iso_dir)
    return {"iso_blocks": blocks, "iso_dir": str(Path(args.iso_dir).expanduser()),
            "iso_need_bytes": room, "iso_free_bytes": free, "iso_room": ok}


def cmd_burn(args):
    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        sys.exit(f"Not a folder: {folder}")
    files, _, links = tree_files(folder)
    already = folder.parent.name == BURNED
    burned_dir = folder.parent / BURNED
    progress("Checking the drive…")
    drive, burns = drive_or_busy()
    progress(f"Measuring {folder.name}…")
    need = image_blocks(folder, udf_only=args.iso)
    iso = Path(args.iso_dir).expanduser() / f"{folder.name}.iso" if args.iso else None
    if args.iso:
        cmd = ["hdiutil", "burn", *(["-verbose"] if args.verbose else []),
               "-speed", str(args.speed), "-underrun", "-verifyburn", str(iso)]
    else:
        cmd = ["drutil", "burn", "-speed", str(args.speed), "-verify", "-eject", str(folder)]
    problems = []
    if folder == args.queue.resolve():
        problems.append("this is the live download folder; make disc folders first")
    if links:
        problems.append(f"it holds {len(links)} alias(es) instead of real files (a preview can't be burned)")
    if not files:
        problems.append("it has no files")
    if burns:
        problems.append("the drive is busy burning " + ", ".join(Path(b["folder"]).name for b in burns))
    elif not drive["present"]:
        problems.append("no burner found (is the drive plugged in?)")
    elif not drive["blank"]:
        problems.append(f"the disc in the drive is not blank (drive reports: {drive['media'] or 'no disc'})")
    elif need > drive["free_blocks"]:
        problems.append(f"the folder needs {need:,} blocks but the disc has {drive['free_blocks']:,}")
    if iso and shutil.disk_usage(iso.parent).free < need * BLOCK + (1 << 30):
        problems.append(f"not enough free space in {iso.parent} for the image")
    free = drive.get("free_blocks") or 0
    total = sum(f.stat().st_size for f in files)
    n_sub = len({f.relative_to(folder).parts[0] for f in files if len(f.relative_to(folder).parts) > 1})
    text = "\n".join([
        f"Folder   {folder}: {len(files)} files, {fmt(total)}"
        + (f", in {n_sub} subfolder(s) and the top level" if n_sub else ""),
        f"Needs    {need:,} blocks ({'UDF image' if args.iso else 'HFS+/ISO 9660/Joliet/UDF, as Finder writes'})"
        + (f", {100 * need / free:.1f}% of the disc" if free else ""),
        f"Disc     {drive.get('media') or 'none'}, {free:,} blocks free; write speeds {drive.get('speeds') or '?'}",
        f"Command  {' '.join(shlex.quote(c) for c in cmd)}",
        f"After    a verified burn moves the folder to {burned_dir}" if not already
        else "After    the folder stays where it is (it is already in Burned)",
        *[f"PROBLEM  {p}" for p in problems]])
    if args.json:
        print(json.dumps({"folder": str(folder), "name": folder.name, "files": len(files), "bytes": total,
                          "need_blocks": need, "free_blocks": free, "media": drive.get("media"),
                          "speeds": drive.get("speeds"), "speed": str(args.speed), "already_burned": already,
                          "burned_dir": str(burned_dir), "problems": problems, "text": text,
                          **image_facts(folder, iso, need, args),
                          "last_failed": with_advice(failed_burns().get(folder.name), drive.get("speeds"))},
                         indent=1))
    else:
        print(text)
    if args.dry_run:
        return
    if problems:
        sys.exit("Can't burn: " + "; ".join(problems))
    if args.terminal:
        launch_in_terminal(args, folder)
        print("Burn started in a Terminal window.")
        return
    if not args.yes and input(f"Burn {folder.name} at {args.speed}x? [y/N] ").strip().lower() not in ("y", "yes"):
        sys.exit("Cancelled.")
    awake = ["caffeinate", "-ims"] if shutil.which("caffeinate") else []    # no sleep mid-burn
    watch, record = start_watch(folder.name) if args.verbose else (None, None)
    said = ""
    try:
        if iso:
            r = subprocess.call(["hdiutil", "makehybrid", "-udf", "-udf-volume-name", folder.name,
                                 "-o", str(iso), str(folder)])
            if r:
                sys.exit(f"Image build failed ({r}).")
        rc, said = run_echoed(awake + cmd)
        # drutil exits 0 even when it says "Burn failed" (seen 23 Dec 2026: a failed
        # verify and a drive that stopped answering both came back 0), so its words count too.
        if not rc and cmd[0] == "drutil" and ("burn failed" in said.lower() or "burn completed" not in said.lower()):
            rc = 1
    finally:
        if iso and iso.exists() and not args.keep_iso:
            iso.unlink()
        if watch:
            time.sleep(2)                                  # let the last log lines arrive
            watch.terminate()
            watch.wait()
            with open(record, "a") as f:
                f.write(f"\n---- what {cmd[0]} printed\n{said}\n")
            print(f"Watch record: {record}")
    if rc:
        print(f"BURN FAILED (exit {rc}); the folder is untouched. Burn it again to a new disc.")
        said_fail = next((l.strip() for l in reversed(said.splitlines()) if "fail" in l.lower()), "")
        drive_words = drive_said()                     # the drive's own code beats the tool's last line
        entry = {"when": dt.datetime.now().isoformat(timespec="minutes"), "speed": str(args.speed),
                 "method": "image" if iso else "folder", **drive_words,
                 "said": " ".join(x for x in (drive_words.get("code"), drive_words.get("words")) if x)
                         or said_fail or f"exit {rc}"}
        note_burn(folder.name, entry)
        advice = burn_advice(failed_burns()[folder.name], drive.get("speeds"))
        print("\n" + advice_text(advice))
        if advice["image"] and not iso:
            try:
                print("  " + retry_note(folder, args.iso_dir, False))
            except SystemExit:
                pass
        sys.exit(rc)
    print("Burn and verify finished OK.")
    note_burn(folder.name, None)
    if not already and not args.no_move:
        burned_dir.mkdir(exist_ok=True)
        dst = unique(burned_dir / folder.name)
        MoveLog("burned").move(folder, dst)
        print(f"Moved the folder to {dst}")


def start_watch(name):
    """Start burnwatch.sh beside the burn (--verbose): it follows macOS's disc recording log, the
    kernel's messages about the drive and whether the drive stays on the USB bus, and sends the
    drive nothing. Returns (process, record file), or (None, None) if the script is missing."""
    script = Path(__file__).resolve().parent / "burnwatch.sh"
    if not script.exists():
        print(f"(no {script.name} beside bluray.py: burning without the watcher)")
        return None, None
    LOG_DIR.mkdir(exist_ok=True)
    record = LOG_DIR / f"watch-{dt.datetime.now():%Y-%m-%d_%H%M%S}-{name}.log"
    print(f"Watching the burn: {record}")
    return subprocess.Popen([str(script), "-q", "-o", str(record)], start_new_session=True), record


def run_echoed(cmd):
    """Run cmd, passing its output through as it comes, and return (exit code, all it printed)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    said = bytearray()
    while chunk := p.stdout.read1(4096):
        said += chunk
        sys.stdout.buffer.write(chunk)
        sys.stdout.buffer.flush()
    return p.wait(), said.decode("utf-8", "replace")


def cmd_unstage(args):
    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir() or folder == args.queue.resolve():
        sys.exit(f"Not a disc folder: {folder}")
    if is_within(folder, args.dest / PREVIEW):
        sys.exit("That is the preview: it holds only aliases, so there is nothing to undo.")
    if folder.parent.name == BURNED and not args.force:
        sys.exit(f"{folder.name} is already burned. Moving it back would put it on another disc "
                 f"(use --force if that is what you want).")
    m = re.match(r"^(.+)-\d{4}-\d{2}-\d{2}(-Part\d+)?$", folder.name)
    if m and m.group(1) != args.prefix:
        sys.exit(f"{folder.name} was made from {m.group(1)}, not {args.queue.name}. "
                 f"Move it back while splitting {m.group(1)} (--queue <its folder>).")
    log = MoveLog("unstage")
    files, empty, _ = tree_files(folder)
    moved, kept = 0, []
    for i, p in enumerate(sorted(files) + sorted(empty)):
        if i % 250 == 0:
            progress(f"Moving files back to {args.queue.name}: {i:,} of {len(files) + len(empty):,}")
        rel = p.relative_to(folder)
        if len(rel.parts) == 1 and rel.name.startswith("."):
            continue                                       # top-level hidden: Finder's, not ours
        dst = args.queue / rel
        if dst.exists():
            kept.append(rel.as_posix())
            continue
        log.move(p, dst)
        moved += 1
        prune(p.parent, folder)
    remove_if_empty(folder)
    print(f"Moved {moved} files and folders from {folder.name} back to {args.queue}."
          + (f"\nMove log: {log.path}" if moved else ""))
    for k in kept[:20]:
        print(f"  kept (same path already in the queue): {k}")
    if len(kept) > 20:
        print(f"  … and {len(kept) - 20} more kept")


def main():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--queue", type=Path, default=default_queue(),
                        help="folder to take files from (default: ~/Downloads/SharedVM; ~/Pictures for photos)")
    common.add_argument("--dest", type=Path, default=Path(os.environ.get("BLURAY_DEST", "~/Downloads")),
                        help="where disc folders, Burned/ and the preview go (default: ~/Downloads)")
    common.add_argument("--prefix", help="disc folder prefix (default: the queue folder's name, "
                                         "e.g. SharedVM or Pictures)")
    common.add_argument("--date", default=dt.date.today().isoformat(), help="folder date (default: today)")
    common.add_argument("--media", choices=sorted(MEDIA_BLOCKS),
                        help=f"size for this disc type (default: the blank disc in the drive, else {DEFAULT_MEDIA})")
    common.add_argument("--blocks", type=int, help="size for exactly this many 2 KB blocks")
    common.add_argument("--margin-mb", type=int, default=16, help="safety margin per disc (default: 16)")
    common.add_argument("--settle", type=float, default=5, help="minutes a file must be unchanged (default: 5)")
    common.add_argument("--json", action="store_true", help="machine-readable output")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", parents=[common], help="drive, disc, queue and disc-folder checks")
    p = sub.add_parser("plan", parents=[common], help="show what stage would do")
    p.add_argument("--items", action="store_true", help="with --json: list every item on each disc")
    sub.add_parser("drive", parents=[common], help="the drive and disc, or the burn that is running (quick)")
    sub.add_parser("sources", parents=[common], help="what is waiting in SharedVM and Pictures (quick estimate)")
    sub.add_parser("preview", parents=[common], help="build the preview folder of aliases, one folder per disc")
    p = sub.add_parser("stage", parents=[common], help="move files into disc folders")
    p.add_argument("--include-partial", action="store_true", help="also make a last folder that isn't full")
    p.add_argument("--max-parts", type=int, default=0, help="make at most this many folders (default: all)")
    p = sub.add_parser("add", parents=[common], help="move chosen files or folders into a disc folder")
    p.add_argument("files", nargs="+")
    p.add_argument("--to", help="disc folder to add to (default: a new one)")
    sub.add_parser("folders", parents=[common], help="list disc folders waiting to be burned")
    p = sub.add_parser("burn", parents=[common], help="burn a disc folder (default 4x, verify, eject, then Burned/)")
    p.add_argument("folder")
    p.add_argument("--speed", default="4", help="burn speed, e.g. 2, 4, 6 or max (default: 4)")
    p.add_argument("--iso", action="store_true", help="burn through a UDF image instead of the folder")
    p.add_argument("--iso-dir", default=tempfile.gettempdir(), help="where the temporary image goes")
    p.add_argument("--keep-iso", action="store_true", help="keep the image after burning")
    p.add_argument("--no-move", action="store_true", help="leave the folder in place after a good burn")
    p.add_argument("--terminal", action="store_true", help="run the burn in a new Terminal window")
    p.add_argument("--verbose", action="store_true",
                   help="record the burn: run burnwatch.sh beside it (disc recording log, kernel and USB "
                        "messages, into logs/watch-*.log) and, with --iso, ask hdiutil for its verbose output")
    p.add_argument("--dry-run", action="store_true", help="run the checks and print the command only")
    p.add_argument("-y", "--yes", action="store_true", help="don't ask for confirmation")
    p = sub.add_parser("unstage", parents=[common], help="move a disc folder's files back to the queue")
    p.add_argument("folder")
    p.add_argument("--force", action="store_true", help="allow it for a folder that is already in Burned")

    args = ap.parse_args()
    args.queue, args.dest = args.queue.expanduser(), args.dest.expanduser()
    args.prefix = args.prefix or args.queue.name or args.queue.resolve().name or "Disc"
    {"status": cmd_status, "plan": cmd_plan, "drive": cmd_drive, "sources": cmd_sources, "preview": cmd_preview,
     "stage": cmd_stage, "add": cmd_add, "folders": cmd_folders, "burn": cmd_burn,
     "unstage": cmd_unstage}[args.cmd](args)


if __name__ == "__main__":
    main()
