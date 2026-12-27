#!/usr/bin/env python3
"""Each skill is installed on its own, so it carries its own copy of the tools that it shares with the others. This keeps the copies equal.

  python3 sync_tools.py                                 says which copies differ, and ends with 1 if any does
  python3 sync_tools.py --write [eyes.py ...]           takes the copy edited since the last commit to the other skills
  python3 sync_tools.py --write eyes.py --from illustration-to-animated-portrait       the same, choosing the good copy: needed when none was edited, or several

Two tools with the same name are copies, also those added later, unless OWN says that they are different programs. LOCAL are the lines that each copy keeps."""
import argparse, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OWN = {"doctor.py", "check.py", "blender/frames.py", "illustration-to-animated-portrait/render.py", "character-turntable-to-blender/h3.py", "character-turntable-to-blender/sheet.py", "illustration-to-short-film/film.py"}
LOCAL = {
    "render.py": r"(?m)^SIZE, CRF, PRESET, BLOCKS = .*$",                     # the size and the quality of each skill
    "comfy.py": r"(?m)^SUBFOLDER = .*$",                                      # where ComfyUI leaves the pictures of each skill
    "geometry.py": r"(?m)^<out>_cam\.json with the field of view\..*$",       # what each skill does with the result
    "grid.py": r"(?m)^For a cut-out from key\.py .*$",
}


def shared():
    """{"eyes.py": {skill: path, ...}, ...}, only what is in two skills or more"""
    found = {}
    for f in sorted((ROOT / "skills").glob("*/tools/**/*")):
        skill, _, name = f.relative_to(ROOT / "skills").as_posix().split("/", 2)
        if f.suffix in (".py", ".sh") and not {name, f"{skill}/{name}"} & OWN: found.setdefault(name, {})[skill] = f
    return {name: copies for name, copies in found.items() if len(copies) > 1}


def core(name, text): return re.sub(LOCAL[name], "", text) if name in LOCAL else text


def edited(name, f):
    old = subprocess.run(["git", "show", f"HEAD:{f.relative_to(ROOT).as_posix()}"], cwd=ROOT, capture_output=True, text=True)
    return old.returncode != 0 or core(name, old.stdout) != core(name, f.read_text(encoding="utf-8"))


def carry(name, text, target):
    """The text of the good copy with the local lines of the one that it replaces"""
    if name not in LOCAL: return text
    mine = re.findall(LOCAL[name], target)
    if len(mine) != len(re.findall(LOCAL[name], text)): raise SystemExit(f"{name}: the copies do not have the same number of local lines; see LOCAL")
    mine = iter(mine); return re.sub(LOCAL[name], lambda _: next(mine), text)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("names", nargs="*", metavar="tool"); p.add_argument("--write", action="store_true"); p.add_argument("--from", dest="source", metavar="skill")
    a = p.parse_args(); tools = shared(); unknown = [n for n in a.names if n not in tools]; left = 0
    if unknown: raise SystemExit(f"not a shared tool: {', '.join(unknown)}; there are {', '.join(tools)}")
    if a.source and not a.names: raise SystemExit("--from needs the names of the tools")
    for name in a.names or tools:
        copies = tools[name]; text = {s: f.read_text(encoding="utf-8") for s, f in copies.items()}; cores = {s: core(name, t) for s, t in text.items()}
        if a.source and a.source not in copies: raise SystemExit(f"{name} is not in {a.source}; it is in {', '.join(copies)}")
        if len(set(cores.values())) == 1: continue
        new = [s for s, f in copies.items() if edited(name, f)]; good = a.source or (new[0] if len({cores[s] for s in new}) == 1 else None)
        if a.write and good:
            for s, f in copies.items():
                if cores[s] != cores[good]: f.write_text(carry(name, text[good], text[s]), encoding="utf-8"); print(f"{name}: {good} -> {s}")
            continue
        left += 1; print(f"{name}: the copies differ. " + "; ".join(s + (" (edited)" if s in new else "") for s in copies) + ("" if good else ". Choose one with --from"))
    if not left and not a.write: print(f"{len(a.names or tools)} shared tools, all the copies are equal")
    return bool(left)


if __name__ == "__main__": raise SystemExit(main())
