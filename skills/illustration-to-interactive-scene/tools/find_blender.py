#!/usr/bin/env python3
"""Prints which Blender the tools use. In a terminal where `blender` is not a command, put this in its place:  "$(python3 tools/find_blender.py)" -b scene.blend ...

BLENDER=/path chooses one, also a Blender.app. Without it: the command `blender` or, on a Mac, the application, which does not add the command when it is dragged to its folder."""
import glob, os, shutil, subprocess, sys


def find():
    """The program, or None"""
    want = os.path.expanduser(os.environ.get("BLENDER", "")).rstrip("/")
    if want: return shutil.which(want + "/Contents/MacOS/Blender" if want.endswith(".app") else want)
    apps = [f for d in ("/Applications", os.path.expanduser("~/Applications")) for f in sorted(glob.glob(d + "/Blender*.app/Contents/MacOS/Blender"), reverse=True)]
    return shutil.which("blender") or next((f for f in apps if os.access(f, os.X_OK)), None)


def exe():
    """The program, or the end of the run with what to do"""
    p = find()
    if not p: raise SystemExit(f"BLENDER={os.environ['BLENDER']} is not a program" if os.environ.get("BLENDER") else "Blender was not found: https://www.blender.org/download/, or say where it is with BLENDER=/path")
    return p


def about():
    """Its version and, if it is not the command `blender`, where it is. Nothing if there is none, or it does not start"""
    p = find()
    if not p: return ""
    v = next((l for l in subprocess.run([p, "--version"], capture_output=True, text=True).stdout.splitlines() if l.startswith("Blender")), "")
    return v if not v or p == shutil.which("blender") else f'{v}   "{p}": the tools find it; in the commands, write that instead of blender'


if __name__ == "__main__": print(__doc__ if len(sys.argv) > 1 else exe())
