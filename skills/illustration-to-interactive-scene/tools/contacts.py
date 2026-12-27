"""Bake planar, two-link IK in master pixels. Complex coordinates use +y down."""

import cmath
import math


def sample(v, t, duration):
    if isinstance(v, (float, int)):
        return v
    y = v.get("base", 0)
    for wave in v.get("wave", []):
        a, n = wave[:2]
        if int(n) != n:
            raise ValueError("A wave needs an integer number of cycles")
        y += a * math.sin(math.tau * (n * t / duration + (wave[2] if len(wave) > 2 else 0)))
    keys = v.get("keys")
    if keys:
        if len(keys) < 2 or any(a[0] >= b[0] for a, b in zip(keys, keys[1:])):
            raise ValueError("Use at least two strictly increasing keys")
        for (start, x), (end, z) in zip(keys, keys[1:]):
            if t <= end:
                break
        u = max(0, min(1, (t - start) / (end - start)))
        if v.get("step"):
            u = int(u)
        elif v.get("ease", True):
            u = u * u * (3 - 2 * u)
        y += x + u * (z - x)
    if not math.isfinite(y):
        raise ValueError("Non-finite motion")
    return y


def world(bones, pose):
    # Parent-first, world-aligned rest axes, as in blender/puppet.py.
    result = {}
    for name, b in bones.items():
        parent = b.get("parent")
        at = complex(*b["at"])
        rotation = 0
        if parent:
            pos, rotation = result[parent]
            at = pos + (at - complex(*bones[parent]["at"])) * cmath.exp(1j * rotation)
        channels = pose.get(name, {})
        move = complex(channels.get("x", 0), channels.get("y", 0))
        result[name] = (
            at + move * cmath.exp(1j * rotation),
            rotation + math.radians(channels.get("roll", 0)),
        )
    return result


def goal(contact, points, bones):
    source, target = contact["source"], contact["target"]
    pos, angle = points[target]
    offset = complex(*contact.get("offset", [0, 0]))
    if contact.get("maintain_offset"):
        offset += complex(*bones[source]["at"]) - complex(*bones[target]["at"])
    return pos + offset * cmath.exp(1j * angle)


def chain(bones, contact):
    tip = contact["source"]
    elbow = bones[tip].get("parent")
    upper = bones.get(elbow, {}).get("parent")
    if not upper or contact.get("type", "ik") != "ik":
        raise ValueError(f"{tip}: IK needs a grandparent, parent and tip")
    return upper, elbow, tip


def solve(bones, pose, c, weight):
    upper, elbow, tip = chain(bones, c)
    points = world(bones, pose)
    a, b, h = [points[n][0] for n in (upper, elbow, tip)]
    u, v = b - a, h - b
    dst = h + weight * (goal(c, points, bones) - h) - a
    if min(abs(u), abs(v), abs(dst)) < 1e-6:
        raise ValueError(f"{tip}: degenerate IK, check joint positions and target")
    cosine = (abs(dst) ** 2 - abs(u) ** 2 - abs(v) ** 2) / (2 * abs(u) * abs(v))
    bend = c.get("bend", 1 if (v / u).imag >= 0 else -1)
    if bend not in (1, -1):
        raise ValueError("bend must be 1 or -1")
    angle = bend * math.acos(min(1, max(-1, cosine)))
    first = cmath.phase(dst / (abs(u) + cmath.rect(abs(v), angle)))
    for n, delta in [(upper, first - cmath.phase(u)), (elbow, angle - cmath.phase(v / u))]:
        q = pose.setdefault(n, {})
        q["roll"] = q.get("roll", 0) + math.degrees(math.remainder(delta, math.tau))


def bake(bones, tracks, contacts, seconds, fps, loop):
    frames = round(seconds * fps)
    if frames < 2 or abs(frames - seconds * fps) > 1e-6:
        raise ValueError("Clip duration must be an exact number of frames (at least two)")
    controlled = set()
    planar = set()
    for c in contacts:
        joints = chain(bones, c)[:2]
        if controlled.intersection(joints):
            raise ValueError("Two contacts cannot drive the same joint")
        controlled.update(joints)
        for n in (c["source"], c["target"]):
            while n:
                planar.add(n)
                n = bones[n].get("parent")
    inputs = []
    passthrough = []
    for tr in tracks:
        for n in [tr["bone"]] if isinstance(tr["bone"], str) else tr["bone"]:
            if n not in bones:
                raise ValueError(f"Unknown bone: {n}")
            if n not in planar:
                passthrough.append({**tr, "bone": n})
                continue
            if set(tr) - {"bone", "x", "y", "roll"}:
                raise ValueError(f"{n}: use x/y/roll only on IK chains and their ancestors")
            inputs.append((n, tr))
    if not contacts:
        return passthrough, {}
    curves = {}
    errors = {c["source"]: 0.0 for c in contacts}
    for frame in range(frames + 1):
        t = frame / fps
        pose = {}
        for n, tr in inputs:
            q = pose.setdefault(n, {})
            for k in tr.keys() - {"bone"}:
                q[k] = q.get(k, 0) + sample(tr[k], t, seconds)
        locked = []
        for c in contacts:
            weight = sample(c.get("influence", 1), t, seconds)
            if not 0 <= weight <= 1:
                raise ValueError("Contact influence must be in [0,1]")
            if weight:
                solve(bones, pose, c, weight)
            if weight == 1:
                locked.append(c)
        points = world(bones, pose)
        for c in locked:
            tip = c["source"]
            err = abs(points[tip][0] - goal(c, points, bones))
            errors[tip] = max(err, errors[tip])
            if err > c.get("tolerance", 0.5):
                raise ValueError(f"Unreachable or conflicting {tip} at {t:.3f}s: {err:.2f}px error")
        for n in controlled:
            pose.setdefault(n, {}).setdefault("roll", 0)
        for n, channels in pose.items():
            tr = curves.setdefault(n, {"bone": n})
            for k, v in channels.items():
                keys = tr.setdefault(k, {"keys": [], "ease": False})["keys"]
                if k == "roll" and keys:
                    v = keys[-1][1] + math.remainder(v - keys[-1][1], 360)
                keys.append([t, v])
    return passthrough + list(curves.values()), errors
