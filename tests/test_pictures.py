"""Regression tests for the Pictures source (2026-12-09), on a sparse mirror of ~/Pictures and a fake drive.

   python3 -I ~/code/bluray/tests/test_pictures.py   -> one PASS/FAIL line per test, then a summary

The mirror copies the names, sizes and dates of the finished files in the real ~/Pictures (it only
reads them; files changed in the last 10 minutes, an export still copying in, are left out) as
sparse files that take no disk space, into a new temporary folder ($BLURAY_TEST_DIR to choose it).
Every expected number comes from that mirror, so the tests hold however Pictures grows. The real
Pictures, Downloads, logs and drive are never touched; the burn test runs a fake drutil and refuses
to start unless that fake is the one found first."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

T = Path(__file__).resolve().parent
S = Path(os.environ.get("BLURAY_TEST_DIR") or tempfile.mkdtemp(prefix="bluray-test-"))
D = S / "demo"
B = str(T.parent / "bluray.py")
P = D / "home/Pictures"
DL = D / "home/Downloads"
VM = DL / "SharedVM"
LIB = P / "Photos Library.photoslibrary"
DATE = time.strftime("%Y-%m-%d")
JUNK = (".DS_Store", ".localized")
LIBS = ["Photo Booth Library", "Photos Library.photoslibrary"]
ENV = dict(os.environ, BLURAY_QUEUE=str(VM), BLURAY_PICTURES=str(P), BLURAY_DEST=str(DL),
           BLURAY_LOGS=str(D / "logs"), BLURAY_SCREENSHOTS=str(P),
           BLURAY_FAKE_DRIVE=json.dumps({"present": True, "name": "Test drive", "media": "BD-R", "blank": True,
                                         "free_blocks": 12219392, "speeds": "2x, 4x, 6x"}))
results = []


def bl(*args, env=None, check=True):
    r = subprocess.run([sys.executable, B, *map(str, args)], capture_output=True, text=True, env=env or ENV)
    if check and r.returncode:
        raise RuntimeError(f"bluray.py {' '.join(map(str, args))} -> {r.returncode}\n{r.stderr}{r.stdout}")
    return r


def plan(queue=P, env=None):
    return json.loads(bl("plan", "--queue", queue, "--json", "--items", env=env).stdout)


def test(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""), flush=True)


def lib_fingerprint():
    os.chmod(LIB, 0o755)
    h = hashlib.sha256()
    for lib in LIBS:
        for root, dirs, files in sorted(os.walk(P / lib)):
            for n in sorted(dirs + files):
                st = os.lstat(Path(root, n))
                h.update(f"{Path(root, n).relative_to(P)} {st.st_size} {st.st_mtime} {st.st_ino}\n".encode())
    os.chmod(LIB, 0)
    return h.hexdigest()[:16]


def files_in(folder):
    """Real files under a folder, not Finder's, not inside a library."""
    return [Path(r, n) for r, d, f in os.walk(folder) if not any(lib in r for lib in LIBS) for n in f if n not in JUNK]


def disc(i):
    return DL / (f"Pictures-{DATE}" + ("" if i == 0 else f"-Part{i + 1}"))


# ---------------------------------------------------------------- the mirror
subprocess.run([sys.executable, "-I", str(T / "mirror_pictures.py"), str(Path.home() / "Pictures"), str(D), "10"],
               capture_output=True, check=True)
os.chmod(LIB, 0)                                         # like macOS privacy protection: unreadable
lib0 = lib_fingerprint()
exported = files_in(P)
total = len(exported)
tops = sorted({f.relative_to(P).parts[0] for f in exported if len(f.relative_to(P).parts) > 1})
stems = {}
for f in exported:
    stems.setdefault((f.parent, f.stem), set()).add(f.suffix.lower())
raw_pairs = sum(1 for k in stems.values() if k == {".jpg", ".rw2"})
print(f"mirror: {total:,} files in {len(tops)} folders + {sum(1 for f in exported if f.parent == P)} loose; {S}\n")

# 1 sources
src = {s["kind"]: s for s in json.loads(bl("sources", "--json").stdout)["sources"]}
pic = src["Pictures"]
test("sources: the estimate counts every exported file, none from the two libraries",
     pic["files"] == total and sorted(pic["libraries"]) == LIBS,
     f"{pic['files']:,} files, {pic['bytes'] / 2**30:.2f} GiB, about {pic['discs']} discs")
test("sources: SharedVM is the current folder, Pictures is offered", src["SharedVM"]["current"] and not pic["current"])

# 2 plan
p = plan()
parts = p["parts"]
L = p["capacity_blocks"] - p["margin_blocks"]
test("plan: discs named Pictures-DATE, -Part2 …; all full but the last",
     [x["folder"] for x in parts] == [disc(i).name for i in range(len(parts))]
     and all(x["full"] for x in parts[:-1]) and p["full_parts"] >= 1,
     " + ".join(f"{x['fill_pct']}%" for x in parts))
test("plan: every disc fits the BD-25 limit (capacity minus 16 MB margin)",
     all(x["blocks"] <= L for x in parts), f"largest {max(x['blocks'] for x in parts):,} <= {L:,} blocks")
names = [e["name"] for x in parts for e in x["entries"]]
test("plan: every exported file is planned, nothing from a library",
     p["ready_files"] == total and sum(x["files"] for x in parts) == total
     and not any("photoslibrary" in n or "Photo Booth" in n for n in names) and p["libraries"] == LIBS)
pairs = sum(1 for x in parts for e in x["entries"] if e["kinds"] == [".jpg", ".rw2"])
test("plan: camera JPG + RW2 pairs stay together as one item", pairs == raw_pairs, f"{pairs:,} pairs")
test("plan: 'removes_empty_folders' is on for Pictures, off for SharedVM",
     p["removes_empty_folders"] is True and plan(VM)["removes_empty_folders"] is False)

# 3 open-file rule: four files from disc 1, held open four ways
fb = D / "fakebin"
fb.mkdir(exist_ok=True)
subprocess.run(["cc", "-O2", "-o", str(fb / "mdworker_shared"), str(T / "holdopen.c")], check=True)
shutil.copy(fb / "mdworker_shared", fb / "ffmpeg")
four = [e for e in parts[0]["entries"] if not e["dir"]][:4]
procs = [subprocess.Popen([str(fb / exe), mode, e["path"], "120"])
         for (exe, mode), e in zip((("mdworker_shared", "r"), ("mdworker_shared", "m"),
                                    ("mdworker_shared", "a"), ("ffmpeg", "r")), four)]
time.sleep(1)
alive = all(pr.poll() is None for pr in procs)
held = sorted(w["item"] for w in plan()["waiting_detail"])
for pr in procs:
    pr.kill()
test("open files: Spotlight reading or memory-mapping doesn't hold a file; a writer or another program does",
     alive and held == sorted([four[2]["name"], four[3]["name"]]), f"held: {[h.rsplit('/', 1)[-1] for h in held]}")

# 4 stage the full discs
bl("stage", "--queue", P)
full = [x for x in parts if x["full"]]
on = [len(files_in(disc(i))) for i in range(len(full))]
test("stage: one folder per full disc, each with its planned files; the rest stays in Pictures",
     on == [x["files"] for x in full] and len(files_in(P)) == total - sum(on) and not disc(len(full)).exists(),
     f"{', '.join(f'{n:,}' for n in on)} files; {total - sum(on):,} left")

# 5 stage the partial disc
bl("stage", "--queue", P, "--include-partial")
left = sorted(x.name for x in P.iterdir())
test("stage partial: Pictures keeps only its libraries and Finder files", sorted(set(left) - set(JUNK)) == LIBS, ", ".join(left))
on_discs = sum(len(files_in(disc(i))) for i in range(len(parts)))
test(f"stage partial: all {total:,} files are in the {len(parts)} disc folders", on_discs == total, f"{on_discs:,}")
test("libraries: untouched (names, sizes, dates, inodes)", lib_fingerprint() == lib0, lib0)

# 6 folders and the wrong-source guard
last = disc(len(parts) - 1)
fl_vm = json.loads(bl("folders", "--json").stdout)["folders"]
fl_pic = json.loads(bl("folders", "--queue", P, "--json").stdout)["folders"]
test("folders: each source lists only its own disc folders", fl_vm == [] and len(fl_pic) == len(parts))
last_n = len(files_in(last))
r = bl("unstage", last, check=False)
test("guard: a Pictures disc folder can't be moved back into SharedVM",
     r.returncode == 1 and "was made from Pictures" in r.stderr and len(files_in(last)) == last_n)

# 7 move back
last_tops = sorted({f.relative_to(last).parts[0] for f in files_in(last) if len(f.relative_to(last).parts) > 1})
bl("unstage", "--queue", P, last)
test(f"move back: {last.name}'s {last_n:,} files and their folders return to Pictures",
     len(files_in(P)) == last_n and not last.exists() and all((P / t).is_dir() for t in last_tops),
     ", ".join(last_tops))

# 8 a screenshot folder inside Pictures stays
keep = last_tops[-1] if last_tops else None
if keep:
    bl("stage", "--queue", P, "--include-partial", env=dict(ENV, BLURAY_SCREENSHOTS=str(P / keep)))
    others = [t for t in last_tops if t != keep]
    test("screenshot folder: if screenshots are saved into a folder in Pictures, it stays (empty)",
         (P / keep).is_dir() and not any((P / keep).iterdir()) and not any((P / t).exists() for t in others), keep)

# 9 loose screenshots at the top of Pictures (where this Mac saves them)
for name, age in (("Screenshot A.png", 3600), ("Screenshot B.png", 30)):
    with open(P / name, "wb") as fh:
        fh.truncate(400_000)
    os.utime(P / name, (time.time() - age,) * 2)
r = bl("add", "--queue", P, "--to", last, P / "Screenshot A.png", P / "Screenshot B.png")
test("new screenshots: a finished one is added; one taken 30 s ago waits",
     (last / "Screenshot A.png").exists() and (P / "Screenshot B.png").exists() and "not finished yet" in r.stdout)

# 10 SharedVM keeps its top-level folders
for rel, size in (("Pictures/a.jpg", 1 << 20), ("Screenshots/b.png", 1 << 20), ("Talk.mp4", 2 << 30),
                  ("Talk.txt", 100), ("burnham/x/clip.mp4", 3 << 30)):
    f = VM / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "wb") as fh:
        fh.truncate(size)
    os.utime(f, (time.time() - 3600,) * 2)
bl("stage", "--include-partial")
test("SharedVM (unchanged): emptied top-level folders stay, deeper ones go; disc named SharedVM-DATE",
     sorted(x.name for x in VM.iterdir()) == ["Pictures", "Screenshots", "burnham"]
     and not (VM / "burnham/x").exists() and (DL / f"SharedVM-{DATE}").is_dir())

# 11 burn (fake drutil) -> Burned
(fb / "drutil").write_text("#!/bin/sh\necho FAKE drutil \"$@\"\nexit 0\n")
(fb / "drutil").chmod(0o755)
env = dict(ENV, PATH=f"{fb}:{os.environ['PATH']}")
probe = subprocess.run(["caffeinate", "-ims", "drutil", "probe"], capture_output=True, text=True, env=env).stdout
assert probe.startswith("FAKE"), "refusing to burn: the fake drutil is not the one that runs"
r = bl("burn", "--queue", P, disc(0), "-y", env=env)
test("burn (fake drutil): verified, then the folder moves to Burned like a SharedVM disc",
     (DL / "Burned" / disc(0).name).is_dir() and not disc(0).exists() and "-speed 4 -verify -eject" in r.stdout,
     "drutil burn -speed 4 -verify -eject")
test("libraries: still untouched at the end", lib_fingerprint() == lib0)

ok = sum(1 for _n, c, _d in results if c)
print(f"\n{ok} of {len(results)} passed")
os.chmod(LIB, 0o755)
if ok == len(results) and not os.environ.get("BLURAY_TEST_DIR"):
    shutil.rmtree(S)                                    # all passed: nothing to look at
else:
    json.dump([{"test": n, "pass": c, "detail": d} for n, c, d in results], open(S / "results.json", "w"), indent=1)
    print(f"kept for a look: {S}")
sys.exit(0 if ok == len(results) else 1)
