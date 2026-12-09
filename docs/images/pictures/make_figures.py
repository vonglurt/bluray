#!/usr/bin/env python3
"""Draws the animated SVG figures for docs/Pictures Archiving Lab Report.md (2026-12-09).

   python3 docs/images/pictures/make_figures.py      -> writes the .svg files next to this script

Six UML views, outside in (context, use cases, components, activity, sequence, states), the seal,
and the disc chart. Each view moves (CSS and SMIL animation, which play in a browser, Finder's
Quick Look and most Markdown previews) and follows the viewer's light or dark mode. The chart's
numbers are the measured plan of ~/Pictures on 2026-12-09."""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent
W, H = 960, 460
LEVELS = ["Context", "Use cases", "Components", "Activity", "Sequence", "States"]

STYLE = """
<style>
  svg { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
  .bg { fill: #ffffff; } .ink { fill: #191919; } .ink2 { fill: #666666; }
  .box { fill: #f6f8fb; stroke: #9aa7b8; stroke-width: 1.5; }
  .sys { fill: #eef4fd; stroke: #257de0; stroke-width: 2; }
  .lib { fill: #fdf1f1; stroke: #c94a4b; stroke-width: 1.5; stroke-dasharray: 5 4; }
  .wait { fill: #fff6e0; stroke: #d28e05; stroke-width: 1.5; }
  .done { fill: #eaf7ec; stroke: #1f9a3a; stroke-width: 1.5; }
  .line { stroke: #7d8a9b; stroke-width: 1.6; fill: none; }
  .flow { stroke: #257de0; stroke-width: 2; fill: none; stroke-dasharray: 7 6; animation: dash 1.1s linear infinite; }
  .no { stroke: #c94a4b; stroke-width: 1.6; fill: none; stroke-dasharray: 3 5; }
  .tok { fill: #257de0; } .tokw { fill: #d28e05; } .tokg { fill: #1f9a3a; }
  .lvl { fill: #e9edf2; } .lvlon { fill: #257de0; } .lvltx { fill: #666666; font-size: 11px; } .lvltxon { fill: #ffffff; font-size: 11px; font-weight: 600; }
  .t { font-size: 13px; } .ts { font-size: 11px; } .tb { font-size: 14px; font-weight: 600; } .th { font-size: 16px; font-weight: 700; }
  .msg { stroke: #257de0; stroke-width: 1.6; fill: none; }
  .hl { animation: hl 6.3s ease-in-out infinite; }
  .hlm { animation: hlm 11s ease-in-out infinite; }
  @keyframes dash { to { stroke-dashoffset: -26; } }
  @keyframes hl { 0%, 28%, 100% { stroke-width: 1.5px; } 7%, 20% { stroke-width: 5px; } }
  @keyframes hlm { 0%, 9%, 100% { stroke-width: 1.6px; } 2%, 6% { stroke-width: 4px; } }
  @media (prefers-reduced-motion: reduce) { .hl, .hlm, .flow { animation: none; } }
  @media (prefers-color-scheme: dark) {
    .bg { fill: #191919; } .ink { fill: #efefef; } .ink2 { fill: #9c9c9c; }
    .box { fill: #23272e; stroke: #5d6b7d; } .sys { fill: #1b2a3d; stroke: #338ced; }
    .lib { fill: #3a2020; stroke: #eb6263; } .wait { fill: #3a3018; stroke: #d28e05; } .done { fill: #1b3320; stroke: #53c556; }
    .line { stroke: #8994a3; } .flow { stroke: #338ced; } .msg { stroke: #338ced; } .no { stroke: #eb6263; } .tok { fill: #338ced; }
    .lvl { fill: #2b2f36; } .lvlon { fill: #338ced; } .lvltx { fill: #9c9c9c; }
  }
</style>
<defs>
  <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
    <path d="M0,0 L10,5 L0,10 z" fill="#7d8a9b"/></marker>
  <marker id="arrb" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
    <path d="M0,0 L10,5 L0,10 z" fill="#257de0"/></marker>
  <marker id="tri" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" markerHeight="12" orient="auto">
    <path d="M0,0 L12,6 L0,12 z" fill="#ffffff" stroke="#7d8a9b" stroke-width="1.2"/></marker>
</defs>
"""


def svg(name, title, desc, body, level=None, h=H):
    strip, dy = "", 0
    if level is not None:                      # where this view sits in the whole: its own row under the title
        x, dy = 20, 34
        for i, lv in enumerate(LEVELS):
            on = i == level
            strip += (f'<rect x="{x + i * 92}" y="40" width="88" height="20" rx="10" class="{"lvlon" if on else "lvl"}"/>'
                      f'<text x="{x + i * 92 + 44}" y="54" text-anchor="middle" class="{"lvltxon" if on else "lvltx"}">'
                      f'{i + 1} {escape(lv)}</text>'
                      + (f'<text x="{x + i * 92 + 90}" y="54" class="lvltx">›</text>' if i < 5 else ""))
        strip += f'<text x="{x + 6 * 92 + 8}" y="54" class="lvltx">outside in: the big picture first, then inward</text>'
    h += dy
    doc = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" '
           f'aria-labelledby="t d"><title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>{STYLE}'
           f'<rect class="bg" width="{W}" height="{h}" rx="14"/>'
           f'<text x="20" y="28" class="th ink">{escape(title)}</text>{strip}'
           f'<g transform="translate(0,{dy})">{body}</g></svg>')
    (OUT / name).write_text(doc)
    print("wrote", OUT / name)


def box(x, y, w, h, label, sub="", cls="box", rx=10, extra=""):
    t = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" class="{cls}" {extra}/>'
    cy = y + h / 2 + (-6 if sub else 5)
    t += f'<text x="{x + w / 2}" y="{cy}" text-anchor="middle" class="tb ink">{escape(label)}</text>'
    for i, s in enumerate(sub.split("\n") if sub else []):
        t += f'<text x="{x + w / 2}" y="{cy + 18 + i * 14}" text-anchor="middle" class="ts ink2">{escape(s)}</text>'
    return t


def text(x, y, s, cls="t ink", anchor="start"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="{cls}">{escape(s)}</text>'


def actor(x, y, label):
    return (f'<g class="line" stroke-width="2"><circle cx="{x}" cy="{y}" r="11"/><path d="M{x},{y + 11} v30 '
            f'M{x - 18},{y + 22} h36 M{x},{y + 41} l-14,22 M{x},{y + 41} l14,22"/></g>'
            + text(x, y + 82, label, "tb ink", "middle"))


def token(path, dur, cls="tok", r=5, begin="0s", shape="rect"):
    mark = (f'<rect x="-6" y="-5" width="12" height="10" rx="2" class="{cls}">' if shape == "rect"
            else f'<circle r="{r}" class="{cls}">')
    close = "</rect>" if shape == "rect" else "</circle>"
    return (mark + f'<animateMotion dur="{dur}" begin="{begin}" repeatCount="indefinite" path="{path}"/>' + close)


def arrow(d, cls="line", head="arr", label=None, lx=0, ly=0, extra=""):
    t = f'<path d="{d}" class="{cls}" marker-end="url(#{head})" {extra}/>'
    if label:
        t += text(lx, ly, label, "ts ink2", "middle")
    return t


# ---------------------------------------------------------------- seal
def seal():
    body = ('<g transform="translate(90,90)">'
            '<g><animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="24s" repeatCount="indefinite"/>'
            + "".join(f'<path d="M0,-84 L7,-70 L-7,-70 z" fill="#257de0" transform="rotate({a})"/>' for a in range(0, 360, 15))
            + '</g><circle r="68" fill="#257de0"/><circle r="60" fill="none" stroke="#ffffff" stroke-width="2" stroke-dasharray="3 4"/>'
            '<text y="-18" text-anchor="middle" fill="#ffffff" font-size="14" font-weight="700" letter-spacing="2">VON GLURT</text>'
            '<text y="8" text-anchor="middle" fill="#ffffff" font-size="22" font-weight="800">✓</text>'
            '<text y="30" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="700" letter-spacing="2">APPROVED</text>'
            '<text y="47" text-anchor="middle" fill="#dce9fb" font-size="9">2026-12-09</text></g>')
    doc = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180" width="140" height="140" role="img" '
           f'aria-label="Von Glurt Approved seal" font-family="system-ui, -apple-system, sans-serif">{body}</svg>')
    (OUT / "seal.svg").write_text(doc)
    print("wrote", OUT / "seal.svg")


# ---------------------------------------------------------------- 1 context
def fig_context():
    b = ""
    b += actor(70, 120, "Paul")
    b += box(220, 70, 200, 86, "~/Pictures", "exported folders\ncamera · iPhone · Saved · Screenshots")
    b += box(220, 196, 200, 70, "macOS Screenshot", "saves new shots loose\ninto ~/Pictures")
    b += box(220, 312, 200, 82, "Photos Library", "photoslibrary\nnever read, never moved", "lib")
    b += box(480, 120, 200, 150, "Blu-ray Archiver", "the app + bluray.py\nsplits · stages · burns", "sys", 16)
    b += box(740, 70, 190, 70, "Disc folders", "~/Downloads/\nPictures-2026-12-09…")
    b += box(740, 175, 190, 70, "BD-R, 4x", "write · verify · eject")
    b += box(740, 280, 190, 70, "Burned", "~/Downloads/Burned", "done")
    b += arrow("M100,140 C150,140 170,113 220,113", label="exports", lx=160, ly=118)
    b += arrow("M100,170 C150,170 170,231 220,231", label="⌘⇧3 / ⌘⇧4", lx=128, ly=232)
    b += arrow("M320,196 V160", label="", lx=0, ly=0)
    b += f'<path d="M420,113 C450,113 450,160 480,170" class="flow" marker-end="url(#arrb)"/>'
    b += f'<path d="M680,170 C710,170 710,105 740,105" class="flow" marker-end="url(#arrb)"/>'
    b += f'<path d="M835,140 V175" class="flow" marker-end="url(#arrb)"/>'
    b += f'<path d="M835,245 V280" class="flow" marker-end="url(#arrb)"/>'
    b += f'<path d="M420,353 C455,353 455,260 480,250" class="no"/>'
    b += text(470, 330, "✕ skipped whole", "ts ink2")
    b += token("M420,113 C450,113 450,160 480,170 L680,170 C710,170 710,105 740,105 L835,105 L835,210 L835,315", "6s")
    b += token("M420,113 C450,113 450,160 480,170 L680,170 C710,170 710,105 740,105 L835,105 L835,210 L835,315", "6s", begin="2s")
    b += token("M420,113 C450,113 450,160 480,170 L680,170 C710,170 710,105 740,105 L835,105 L835,210 L835,315", "6s", "tokg", begin="4s")
    b += text(20, 440, "Everything outside the Photos library flows to disc and then to Burned; the library stays where Photos keeps it.", "ts ink2")
    svg("fig1-context.svg", "Fig. 1 — Context: where the Pictures archive sits",
        "UML context view. Paul exports photos into ~/Pictures; macOS saves screenshots there. The Blu-ray Archiver moves the "
        "exported files into dated disc folders, burns them at 4x, then files them in Burned. The Photos library is skipped.",
        b, level=0)


# ---------------------------------------------------------------- 2 use cases
def fig_usecases():
    b = actor(90, 175, "Paul")
    b += actor(890, 110, "Screenshot")
    b += '<rect x="200" y="50" width="620" height="390" rx="18" class="box" fill-opacity=".4"/>'
    b += text(800, 74, "Blu-ray Archiver", "tb ink", "end")
    left = [(95, "Split Pictures"), (165, "1 Preview the discs"), (235, "2 Make Disc Folders"),
            (305, "3 Burn at 4x, verify"), (375, "Move Back")]
    for i, (cy, label) in enumerate(left):
        b += (f'<ellipse cx="360" cy="{cy}" rx="112" ry="28" class="sys hl" style="animation-delay:{i * 0.7:.1f}s"/>'
              + text(360, cy + 5, label, "t ink", "middle"))
        b += f'<path d="M112,195 L248,{cy}" class="line"/>'
    right = [(135, "Wait 5 min for a new shot", "wait"), (305, "File in Burned", "done")]
    for i, (cy, label, cls) in enumerate(right):
        b += (f'<ellipse cx="650" cy="{cy}" rx="118" ry="28" class="{cls} hl" style="animation-delay:{(i + 5) * 0.7:.1f}s"/>'
              + text(650, cy + 5, label, "t ink", "middle"))
    b += '<path d="M868,130 L768,135" class="line"/>'
    b += arrow("M472,305 L530,305", "line", label="«include»", lx=501, ly=296)
    b += arrow("M560,160 C500,190 470,210 466,226", "line", label="«extend»", lx=548, ly=205)
    b += ('<path d="M540,360 h230 l14,14 v52 h-244 z" class="lib"/><path d="M770,360 v14 h14" class="lib"/>'
          + text(552, 384, "constraint, every case:", "ts ink")
          + text(552, 402, "Photos Library.photoslibrary is", "ts ink2")
          + text(552, 418, "never read, split or moved", "ts ink2"))
    svg("fig2-usecases.svg", "Fig. 2 — Use cases: what Paul does, what the app guarantees",
        "UML use-case view: Paul splits Pictures, previews, makes disc folders, burns at 4x with verify, or moves a disc "
        "folder back; a burn includes filing in Burned; a new screenshot extends Make by waiting five minutes; the Photos "
        "library is left alone in every case.", b, level=1)


# ---------------------------------------------------------------- 3 components
def fig_components():
    b = box(30, 70, 270, 340, "", "", "sys", 16)
    b += text(165, 96, "Blu-ray Archiver.app (SwiftUI)", "tb ink", "middle")
    for i, (n, s) in enumerate([("HeaderBar", "Splitting ▾ SharedVM · Pictures"), ("SourceSuggestions", "shown when no full disc"),
                                ("PreviewCard", "discs · Left alone: library"), ("Make · Burn · Burned", "steps 2 and 3")]):
        b += box(50, 112 + i * 72, 230, 58, n, s)
    b += box(380, 70, 260, 340, "", "", "box", 16)
    b += text(510, 96, "bluray.py (all the rules)", "tb ink", "middle")
    for i, (n, s) in enumerate([("sources", "quick size of each folder"), ("plan · preview", "scan, pair, pack exactly"),
                                ("stage · add · unstage", "move + prune (keep rule)"), ("burn", "4x, verify, → Burned")]):
        b += box(400, 112 + i * 72, 220, 58, n, s)
    b += box(720, 70, 210, 340, "", "", "box", 16)
    b += text(825, 96, "macOS", "tb ink", "middle")
    for i, (n, s) in enumerate([("lsof -F pcan", "who has it open, how"), ("hdiutil makehybrid", "-print-size: exact blocks"),
                                ("defaults", "screenshot location"), ("drutil burn", "-speed 4 -verify -eject")]):
        b += box(740, 112 + i * 72, 170, 58, n, s)
    for i in range(4):
        y = 141 + i * 72
        b += f'<path d="M280,{y} L400,{y}" class="flow" marker-end="url(#arrb)"/>'
        b += f'<path d="M620,{y} L740,{y}" class="flow" marker-end="url(#arrb)"/>'
    b += text(340, 430, "JSON + @progress lines", "ts ink2", "middle")
    b += text(680, 430, "subprocess", "ts ink2", "middle")
    b += token("M280,141 L400,141", "2.4s", shape="circle")
    b += token("M280,213 L400,213", "2.4s", shape="circle", begin="0.8s")
    b += token("M620,213 L740,213", "2.4s", shape="circle", begin="1.6s")
    b += token("M620,285 L740,285", "2.4s", shape="circle", begin="0.4s")
    svg("fig3-components.svg", "Fig. 3 — Components: the app shows, bluray.py decides, macOS measures",
        "UML component view. Four SwiftUI parts call four bluray.py commands over JSON; bluray.py calls lsof, hdiutil, "
        "defaults and drutil.", b, level=2)


# ---------------------------------------------------------------- 4 activity
def fig_activity():
    b = '<circle cx="50" cy="110" r="11" class="tok"/>'
    nodes = [(90, 85, 130, "Walk ~/Pictures"), (290, 85, 0, ""), (380, 85, 150, "Pair by name"),
             (580, 85, 0, ""), (670, 85, 150, "Pack A→Z, exact")]
    b += box(90, 85, 130, 50, "Walk ~/Pictures", rx=24)
    b += '<path d="M290,110 l22,-22 l22,22 l-22,22 z" class="box"/>' + text(312, 74, "a library?", "ts ink2", "middle")
    b += box(362, 85, 166, 50, "Pair by name", "JPG+RW2 · HEIC+MOV+xmp", rx=24)
    b += '<path d="M580,110 l22,-22 l22,22 l-22,22 z" class="box"/>' + text(602, 74, "finished?", "ts ink2", "middle")
    b += box(670, 85, 150, 50, "Pack A→Z, exact", "hdiutil -print-size", rx=24)
    b += box(250, 200, 124, 44, "Skip it whole", cls="lib", rx=22)
    b += box(540, 200, 124, 44, "Wait, next disc", "<5 min or written", "wait", rx=22)
    b += box(670, 300, 150, 50, "Make disc folders", "move, keep paths", rx=24)
    b += box(436, 300, 196, 50, "Remove emptied folders", "keep the screenshot folder", rx=24)
    b += box(240, 300, 160, 50, "Burn 4x + verify", "Terminal, caffeinate", rx=24)
    b += box(40, 300, 150, 50, "Move to Burned", "", "done", rx=24)
    b += '<circle cx="115" cy="400" r="12" class="line" stroke-width="2"/><circle cx="115" cy="400" r="7" class="tokg"/>'
    for d in ("M61,110 L90,110", "M220,110 L290,110", "M334,110 L362,110", "M528,110 L580,110", "M624,110 L670,110",
              "M745,135 V300", "M670,325 L632,325", "M436,325 L400,325", "M240,325 L190,325", "M115,350 V388"):
        b += arrow(d)
    b += arrow("M312,132 V200", label="yes", lx=326, ly=170) + text(340, 100, "no", "ts ink2")
    b += arrow("M602,132 V200", label="no", lx=614, ly=170) + text(640, 104, "yes", "ts ink2")
    path = "M50,110 L90,110 L220,110 L290,110 L334,110 L362,110 L528,110 L580,110 L624,110 L670,110 L745,110 L745,325 L632,325 L436,325 L400,325 L240,325 L190,325 L115,325 L115,395"
    b += token(path, "8s") + token(path, "8s", begin="2.7s") + token(path, "8s", "tokg", begin="5.4s")
    b += token("M312,110 L312,222", "4s", "tokw", shape="circle", begin="1s")
    svg("fig4-activity.svg", "Fig. 4 — Activity: one pass from ~/Pictures to Burned",
        "UML activity view: walk Pictures; skip any photo library whole; pair files by name; hold back files changed in the "
        "last 5 minutes or open for writing; pack in alphabetical order by exact size; make disc folders; remove emptied "
        "folders except the screenshot folder; burn at 4x with verify; move to Burned.", b, level=3)


# ---------------------------------------------------------------- 5 sequence
def fig_sequence():
    cols = [("Paul", 70), ("App", 230), ("bluray.py", 420), ("hdiutil", 620), ("drutil", 820)]
    b = ""
    for n, x in cols:
        b += box(x - 60, 48, 120, 34, n, cls="sys" if n in ("App", "bluray.py") else "box", rx=8)
        b += f'<path d="M{x},82 V462" class="line" stroke-dasharray="4 4"/>'
    b += ('<rect x="398" y="146" width="244" height="94" rx="4" class="wait" fill-opacity=".3"/>'
          '<path d="M398,146 h40 v12 l-6,6 h-34 z" class="wait"/>' + text(403, 159, "loop", "ts ink")
          + text(448, 159, "until H(n) ≤ L < H(n+1)", "ts ink2"))
    msgs = [(70, 230, 104, "Splitting ▾ Pictures"), (230, 420, 130, "sources · plan --json --items"),
            (420, 620, 184, "print-size: 612 items"), (620, 420, 206, "12,180,248 blocks ≤ L"),
            (420, 620, 230, "621 ✕ 616 ✕ 614 ✕ 613 ✕"), (420, 230, 264, "Disc 1 99.7 % · Disc 2 51.3 %"),
            (70, 230, 296, "Make Disc Folders"), (230, 420, 320, "stage --queue ~/Pictures"),
            (420, 230, 344, "Pictures-2026-12-09 made"), (70, 230, 376, "Burn at 4x"),
            (230, 820, 400, "burn --terminal → drutil -speed 4 -verify -eject"), (820, 420, 424, "rc 0 → folder to Burned"),
            (420, 70, 448, "notification: burned, verified")]
    route = []
    for i, (a, c, y, label) in enumerate(msgs):
        end = c - 8 if c > a else c + 8
        b += (f'<path d="M{a},{y} L{end},{y}" class="msg hlm" style="animation-delay:{i * 0.85:.2f}s" marker-end="url(#arrb)"/>'
              + text((a + c) / 2, y - 5, label, "ts ink", "middle"))
        route.append(f"M{a},{y} L{end},{y}")
    b += token(" ".join(route), "11s", shape="circle")
    svg("fig5-sequence.svg", "Fig. 5 — Sequence: Split Pictures, Preview, Make, Burn",
        "UML sequence view, measured on 2026-12-09: the app asks bluray.py for sources and the plan; bluray.py measures with "
        "hdiutil five times for disc 1; Make stages Pictures-2026-12-09; Burn runs drutil at 4x with verify, then the folder "
        "moves to Burned.", b, level=4, h=480)


# ---------------------------------------------------------------- 6 states
def fig_states():
    st = [("In Pictures", 70, 120, "box"), ("Waiting", 290, 60, "wait"), ("Ready", 290, 190, "sys"),
          ("In a disc folder", 510, 190, "sys"), ("On a verified disc", 730, 190, "done"), ("Library file", 70, 340, "lib")]
    b = '<circle cx="36" cy="145" r="9" class="tok"/>' + arrow("M45,145 L70,145")
    for i, (n, x, y, cls) in enumerate(st):
        sub = {"Waiting": "changed < 5 min, or\nopen for writing", "In a disc folder": "~/Downloads/Pictures-…",
               "On a verified disc": "folder in Burned", "Library file": "never a state change",
               "In Pictures": "exported / screenshot", "Ready": "finished, paired"}[n]
        b += box(x, y, 160, 56, n, sub, f"{cls} hl", 28, f'style="animation-delay:{i * 0.9:.1f}s"')
    b += arrow("M230,135 C262,120 270,95 290,90", label="just saved", lx=244, ly=100)
    b += arrow("M370,116 V190", label="5 min quiet", lx=412, ly=158)
    b += arrow("M230,160 C255,190 270,210 290,214", label="already quiet", lx=236, ly=206)
    b += arrow("M450,218 L510,218", label="Make", lx=480, ly=210)
    b += arrow("M670,218 L730,218", label="Burn ✓", lx=700, ly=210)
    b += arrow("M560,246 C540,330 250,330 150,176", label="Move Back (its folders come back too)", lx=380, ly=322)
    b += arrow("M610,246 C610,296 660,296 650,252", label="burn ✕: stays", lx=650, ly=304)
    b += arrow("M890,218 L913,218")
    b += '<circle cx="926" cy="218" r="12" class="line" stroke-width="2"/><circle cx="926" cy="218" r="7" class="tokg"/>'
    b += token("M36,145 L70,145 L230,135 C262,120 270,95 290,90 L370,116 L370,190 L450,218 L510,218 L670,218 L730,218 L912,218", "9s")
    svg("fig6-states.svg", "Fig. 6 — States: the life of one picture",
        "UML state view of one file: in Pictures; waiting while it is fresh or being written; ready; in a disc folder after "
        "Make; on a verified disc in Burned. Move Back returns it. A library file never changes state.", b, level=5)


# ---------------------------------------------------------------- chart: what is on each disc
def chart():
    usable = 23.29                                       # GiB: (12,219,392 − 8,192) × 2,048 bytes
    discs = [("Disc 1", "Pictures-2026-12-09", 99.7, [23.223, 0, 0, 0]),
             ("Disc 2", "Pictures-2026-12-09-Part2", 51.3, [4.939, 5.547, 0.022, 1.446])]
    names = ["2024-04-24 camera", "iphoneNovember2026", "Saved", "Screenshots"]
    left, right, top = 150, 60, 92
    plot = W - left - right
    x = lambda v: left + plot * v / 25.0
    b = ('<style>.s1{fill:#257de0}.s2{fill:#f47230}.s3{fill:#00b894}.s4{fill:#f2a600}.grid{stroke:#e7e7e7}.base{stroke:#c2c2c2}'
         '.cap{stroke:#191919;stroke-dasharray:5 4}'
         '@media (prefers-color-scheme: dark){.s1{fill:#338ced}.s2{fill:#e76624}.s3{fill:#00a888}.s4{fill:#d28e05}'
         '.grid{stroke:#303030}.base{stroke:#474747}.cap{stroke:#efefef}}'
         '</style>')
    for i, n in enumerate(names):                      # legend, in block order
        lx = left + i * 165
        b += f'<rect x="{lx}" y="48" width="12" height="12" rx="3" class="s{i + 1}"/>' + text(lx + 18, 59, n, "ts ink2")
    for t in range(0, 26, 5):
        b += f'<line x1="{x(t)}" x2="{x(t)}" y1="{top - 8}" y2="{top + 150}" class="grid"/>'
        b += text(x(t), top + 168, f"{t}", "ts ink2", "middle")
    b += text(left + plot / 2, top + 188, "GiB on the disc (exact plan of ~/Pictures, 2026-12-09)", "ts ink2", "middle")
    b += f'<line x1="{x(usable)}" x2="{x(usable)}" y1="{top - 14}" y2="{top + 150}" class="cap"/>'
    b += text(x(usable) - 6, top + 2, "23.29 GiB usable on a BD-25", "ts ink2", "end")
    for r, (lab, folder, pct, vals) in enumerate(discs):
        y = top + 22 + r * 64
        b += text(left - 12, y + 9, lab, "tb ink", "end") + text(left - 12, y + 25, f"{pct}% full", "ts ink2", "end")
        acc = 0.0
        segs = [(i, v) for i, v in enumerate(vals) if v > 0]
        for j, (i, v) in enumerate(segs):
            x0, x1 = x(acc), x(acc + v)
            gap = 2 if j < len(segs) - 1 else 0
            w = max(1.0, x1 - x0 - gap)
            first, last = j == 0, j == len(segs) - 1
            rx = 4 if (first or last) else 0
            tip = f"{names[i]}: {v:.2f} GiB on {lab}"
            b += (f'<rect x="{x0:.1f}" y="{y}" width="{w:.1f}" height="22" rx="{rx}" class="s{i + 1}">'
                  f'<title>{escape(tip)}</title></rect>')
            if w > 70:
                ink = "#0b0b0b" if i == 3 else "#ffffff"
                b += f'<text x="{x0 + 8:.1f}" y="{y + 15}" class="ts" fill="{ink}" font-weight="600">{v:.2f}</text>'
            acc += v
        b += text(x(acc) + 8, y + 15, f"{acc:.2f} GiB", "ts ink")
    doc_h = 300
    svg("chart-discs.svg", "What goes on each disc, by folder",
        "Stacked bars. Disc 1: 23.22 GiB, all from 2024-04-24 camera, 99.7% of the disc. Disc 2: 4.94 GiB camera, "
        "5.55 GiB iphoneNovember2026, 0.02 GiB Saved, 1.45 GiB Screenshots = 11.95 GiB, 51.3%. Dashed line: 23.29 GiB usable.",
        b, level=None, h=doc_h)


if __name__ == "__main__":
    seal()
    fig_context()
    fig_usecases()
    fig_components()
    fig_activity()
    fig_sequence()
    fig_states()
    chart()
