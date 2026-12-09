"""Make a sparse-file mirror of a Pictures folder (same paths, sizes, dates; no data, no disk space),
plus a demo home with an empty SharedVM and two stand-in photo libraries that must never be read.
   mirror_pictures.py SRC_PICTURES DEMO_ROOT [SETTLED_MIN]

SRC is only read; its photo libraries are skipped. With SETTLED_MIN, files changed in the last
SETTLED_MIN minutes are left out (an export still copying in), so the mirror holds finished files
only. A file that vanishes while the folder is read is skipped."""
import os, sys, time
from pathlib import Path
src, root = Path(sys.argv[1]), Path(sys.argv[2])
settled = float(sys.argv[3]) * 60 if len(sys.argv) > 3 else None
now = time.time()
pics = root / "home/Pictures"
vm = root / "home/Downloads/SharedVM"
for d in (pics, vm / "Pictures", vm / "Screenshots", root / "logs"):
    d.mkdir(parents=True, exist_ok=True)
n = total = skipped = 0
for dirpath, dirs, files in os.walk(src):
    rel = Path(dirpath).relative_to(src)
    dirs[:] = [d for d in dirs if not d.endswith(".photoslibrary")]
    (pics / rel).mkdir(parents=True, exist_ok=True)
    for f in files:
        try:
            st = os.lstat(Path(dirpath) / f)
        except OSError:                         # gone while we looked (an export renames its temp files)
            skipped += 1
            continue
        if settled is not None and now - st.st_mtime < settled:
            skipped += 1
            continue
        dst = pics / rel / f
        with open(dst, "wb") as fh:
            fh.truncate(st.st_size)
        os.utime(dst, (st.st_atime, st.st_mtime))
        n += 1; total += st.st_size
# a stand-in Photos library and a Photo Booth library: must never be read or moved
lib = pics / "Photos Library.photoslibrary"
for sub in ("database", "originals/0", "resources"):
    (lib / sub).mkdir(parents=True, exist_ok=True)
(lib / "database/Photos.sqlite").write_bytes(b"demo")
with open(lib / "originals/0/0A1B.heic", "wb") as fh:
    fh.truncate(3 << 30)
pb = pics / "Photo Booth Library/Pictures"
pb.mkdir(parents=True, exist_ok=True)
(pb / "Photo on 1-1-26.jpg").write_bytes(b"x")
old = time.time() - 3600
for p in (lib / "database/Photos.sqlite", lib / "originals/0/0A1B.heic", pb / "Photo on 1-1-26.jpg"):
    os.utime(p, (old, old))
print(f"mirrored {n} files, {total / (1 << 30):.2f} GiB into {pics}" + (f"; left out {skipped} unsettled" if skipped else ""))
