#!/usr/bin/env python3
"""Check the TouchDesigner project before it is published.

    python3 scripts/check_project.py handtracked-vfx.toe [--render]

A .toe is a packed file, so a change to it cannot be read on GitHub. This unpacks a
copy with TouchDesigner's own toeexpand and checks three things:

1. Nothing in the project opens a network port, apart from the MediaPipe plugin.
2. No setting holds a path to somebody's home folder.
3. Every way from a quad to the picture passes that quad's gate, which hides it when
   a hand is out of view.

--render then opens a second copy in TouchDesigner for a few seconds. Made-up hand
positions and a still picture stand in for the plugin, so it needs no camera. With
either hand missing, the output must be identical to the output with no hands.
"""

import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

APP = Path("/Applications/TouchDesigner.app/Contents/MacOS")
PLUGIN = "project1/MediaPipe/"
SERVERS = {"DAT:webserver", "DAT:tcpip", "DAT:udpin", "DAT:oscin", "CHOP:oscin"}


def unpack(toe, folder):
    shutil.copyfile(toe, folder / "project.toe")
    # toeexpand can return an error code after it has worked, so look at what it made.
    subprocess.run([APP / "toeexpand", "project.toe"], cwd=folder, capture_output=True)
    parts = folder / "project.toe.dir"
    return {
        str(f.relative_to(parts)): f.read_bytes().decode("utf-8", "replace")
        for f in parts.rglob("*")
        if f.is_file() and f.suffix != ".vfs"  # the plugin's packed web page
    }


def servers(files):
    return [
        name for name, text in files.items()
        if name.endswith(".n") and text.split("\n")[0] in SERVERS and not name.startswith(PLUGIN)
    ]


def home_paths(files):
    return [name for name, text in files.items() if re.search(r"/Users/|\\Users\\|/home/", text)]


def ungated(files):
    """Each way from a corner-pinned quad to out1 that does not pass its gate."""
    def inputs(op):
        block = re.search(r"inputs\s*\{(.*?)\}", files.get(f"project1/{op}.n", ""), re.S)
        return [line.split()[1] for line in block[1].strip().split("\n")] if block else []

    def walk(op, path):
        if files.get(f"project1/{op}.n", "").startswith("TOP:corner"):
            gated = any(f"op('{op}')" in files.get(f"project1/{p}.parm", "") for p in path)
            return [] if gated else [" > ".join([op, *reversed(path)])]
        return [found for i in inputs(op) for found in walk(i, [*path, op])]

    return walk("out1", [])


# Runs inside TouchDesigner. `folder` is filled in by render().
SCRIPT = '''
folder = FOLDER
FINGERS = ["thumb_tip", "index_finger_tip", "middle_finger_tip", "pinky_tip"]
PLACES = {
    "h1": [(.33, .77), (.20, .75), (.17, .59), (.21, .35)],
    "h2": [(.83, .49), (.92, .31), (.91, .14), (.77, .02)],
}
CASES = {"both": ["h1", "h2"], "h1-only": ["h1"], "h2-only": ["h2"], "none": []}

def onStart():
    run("args[0].module.set_up()", me, delayFrames=30)

def set_up():
    here = me.parent()
    table = here.create(tableDAT, "pretend_table")
    hands = here.create(dattoCHOP, "pretend_hands")
    hands.par.dat, hands.par.output = table, "chanperrow"
    hands.par.firstcolumn, hands.par.firstrow = "names", "values"
    for hand in PLACES:
        here.op(hand).inputConnectors[0].connect(hands)
    photo = here.create(moviefileinTOP, "pretend_camera")
    photo.par.file = app.samplesFolder + "/Map/Banana.tif"
    here.op("null_video").inputConnectors[0].connect(photo)
    pose(list(CASES))

def pose(cases):
    if not cases:
        project.quit(force=True)
        return
    table = op("pretend_table")
    table.clear()
    for hand, places in PLACES.items():
        for finger, place in zip(FINGERS, places):
            for axis, value in zip("xy", place):
                # The plugin reports a lost hand as zeros.
                table.appendRow([f"{hand}:{finger}:{axis}", value if hand in CASES[cases[0]] else 0])
    run("args[0].module.shoot(args[1])", me, cases, delayFrames=20)

def shoot(cases):
    op("out1").cook(force=True)
    op("out1").save(f"{folder}/{cases[0]}.png")
    pose(cases[1:])
'''


def render(folder):
    """Run the unpacked project with pretend hands. Returns the picture for each case."""
    parts, listing = folder / "project.toe.dir", folder / "project.toe.toc"
    drop = re.compile(r"project1/(MediaPipe|hand_tracking)[./]")
    names = [n for n in listing.read_text().splitlines() if not drop.match(n)]
    at = names.index("project1/out1.n")
    names[at:at] = [f"project1/pretend.{kind}" for kind in ("n", "parm", "text")]
    listing.write_text("\n".join(names) + "\n")

    script = SCRIPT.replace("FOLDER", repr(str(folder)), 1).encode()
    (parts / "project1/pretend.n").write_text("DAT:execute\ntile 0 0 130 90\nflags =  parlanguage 0\nend\n")
    (parts / "project1/pretend.parm").write_text("?\nstart 0 on\nlanguage 0 python\n?\n")
    (parts / "project1/pretend.text").write_bytes(b"2\n*" + struct.pack(">6I", 1, 1, 1, 1, 2, len(script)) + script)
    (folder / "project.toe").unlink()
    subprocess.run([APP / "toecollapse", "project.toe"], cwd=folder, capture_output=True)

    window = subprocess.Popen(
        [APP / "TouchDesigner", folder / "project.toe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        window.wait(timeout=60)
    except subprocess.TimeoutExpired:
        window.terminate()
    time.sleep(0.5)
    return {f.stem: f.read_bytes() for f in folder.glob("*.png")}


def main():
    args = [a for a in sys.argv[1:] if a != "--render"]
    if len(args) != 1:
        sys.exit(__doc__)
    problems = []
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp).resolve()
        files = unpack(args[0], folder)
        if "project1/out1.n" not in files:
            sys.exit(f"Could not unpack {args[0]}. Is it a full copy, and is TouchDesigner installed?")
        problems += [f"{place} opens a network port" for place in servers(files)]
        problems += [f"{place} holds a home folder path" for place in home_paths(files)]
        problems += [f"{way} reaches the picture without a gate" for way in ungated(files)]
        if "--render" in sys.argv:
            pictures = render(folder)
            if set(pictures) != {"both", "h1-only", "h2-only", "none"}:
                sys.exit(f"TouchDesigner saved only these pictures: {sorted(pictures)}")
            if pictures["both"] == pictures["none"]:
                problems.append("the effect does not show with both hands in view")
            problems += [
                f"something is still drawn with {case.replace('-', ' ')} in view"
                for case in ("h1-only", "h2-only") if pictures[case] != pictures["none"]
            ]
    print("\n".join(problems) or "No problems found.")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
