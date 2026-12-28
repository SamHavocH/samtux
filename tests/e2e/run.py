#!/usr/bin/env python3
"""End-to-end check of the built binary against fake_adb.py, without a phone or a visible window.

Usage: tests/e2e/run.py [software|nvdec|vaapi ...]   (default: software)
Needs ffmpeg with libx264/libx265 and a C compiler.
"""
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = pathlib.Path(tempfile.mkdtemp(prefix="bscrcpy-e2e-"))
PORT = "27998"


def run(*args, **env):
    for name in ("control.bin", "calls.txt"):
        (WORK / name).unlink(missing_ok=True)
    return subprocess.run(
        [ROOT / "build/bscrcpy", "--adb", HERE / "fake_adb.py", "--port", PORT, *args], cwd=ROOT,
        env={**os.environ, "SDL_VIDEODRIVER": "dummy", "FAKE_ADB_DIR": str(WORK), **env},
        capture_output=True, text=True, timeout=60)


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name)
    if not ok:
        print(detail)
        check.failed = True


check.failed = False


def control_messages(raw):
    """Splits what the phone received, using only the lengths of the scrcpy 5.1 protocol."""
    out = []
    while raw:
        kind = raw[0]
        size = {0: 14, 2: 32, 3: 21, 4: 2, 10: 2}.get(kind)
        if kind == 1:
            size = 5 + struct.unpack(">I", raw[1:5])[0]
        elif kind == 9:
            size = 14 + struct.unpack(">I", raw[10:14])[0]
        assert size, f"unknown message type {kind}"
        out.append(raw[:size])
        raw = raw[size:]
    return out


def main():
    r = run("--probe")
    check("probe reads both sessions", "video: 720x1600" in r.stdout and "video: 1600x720" in r.stdout
          and "60 frames, 4 key" in r.stdout and r.returncode == 0, r)
    calls = (WORK / "calls.txt").read_text()
    check("tunnel is removed", f"forward --remove tcp:{PORT}" in calls, calls)

    for decoder in sys.argv[1:] or ["software"]:
        for codec in ("h264", "h265"):
            r = run("--decoder", decoder, "--codec", codec)
            check(f"{decoder} {codec}: every frame decoded, rotation included",
                  r.returncode == 0 and "60 frames" in r.stderr and "60 decoded" in r.stderr, r)

        shot, ref = WORK / "shot.ppm", WORK / "ref.ppm"
        # One frame per clip, so that the picture cannot be a later one.
        r = run("--decoder", decoder, "--screenshot", shot, FAKE_FRAMES="1", FAKE_GAP="2")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=720x1600:rate=60",
                        "-frames:v", "1", ref], check=True)
        psnr = subprocess.run(["ffmpeg", "-hide_banner", "-i", shot, "-i", ref, "-lavfi", "psnr", "-f", "null", "-"],
                              capture_output=True, text=True).stderr
        found = re.search(r"average:([\d.]+|inf)", psnr)
        check(f"{decoder}: picture matches the source (PSNR {found and found[1]})",
              r.returncode == 0 and found and float(found[1]) > 25, (r, psnr))

    r = run("--decoder", "software", FAKE_CUT="1")
    check("a cut stream is reported", "in the middle of a packet" in r.stderr, r)
    r = run("--decoder", "software", FAKE_DELAY="2")
    check("a slow phone is waited for", "60 decoded" in r.stderr, r)

    so = WORK / "inject.so"
    subprocess.run(["cc", "-shared", "-fPIC", "-o", so, HERE / "inject.c", "-lSDL2", "-lpthread"], check=True)
    r = run("--decoder", "software", "--turn-screen-off", LD_PRELOAD=str(so), FAKE_FRAMES="600",
            FAKE_CLIPBOARD="do celular")
    msgs = control_messages((WORK / "control.bin").read_bytes())
    check("quit shortcut ends the program", r.returncode == 0 and "disconnected" not in r.stderr, r)
    touch = [struct.unpack(">BBQiiHHHII", m) for m in msgs if m[0] == 2]
    mouse = 2**64 - 1
    want = [(2, 0, mouse, 360, 800, 720, 1600, 0xffff, 1, 1), (2, 2, mouse, 0, 800, 720, 1600, 0xffff, 0, 1),
            (2, 1, mouse, 0, 800, 720, 1600, 0, 1, 0)]
    near = len(touch) == 3 and all(
        abs(g[3] - w[3]) <= 3 and abs(g[4] - w[4]) <= 3 and g[:3] + g[5:] == w[:3] + w[5:]
        for g, w in zip(touch, want))
    check("tap and drag land on the right pixels", near, touch)
    rest = [m for m in msgs if m[0] != 2]
    scroll = [struct.unpack(">BiiHHhhI", m) for m in rest if m[0] == 3]
    check("scroll", len(scroll) == 1 and scroll[0][5:] == (0, -2048, 0), scroll)
    clip = [m for m in rest if m[0] == 9]
    check("phone clipboard reaches the desktop and pastes back",
          any(m[9] == 1 and m[14:] == b"do celular" for m in clip), clip)
    others = [m for m in rest if m[0] not in (3, 9)]
    key = lambda action, code, meta=0: struct.pack(">BBIII", 0, action, code, 0, meta)
    check("screen off, Enter, text, back, home, screen on", others == [
        b"\x0a\x00", key(0, 66), key(1, 66), b"\x01\0\0\0\x04" + "olá".encode(), b"\x04\x00", b"\x04\x01",
        key(0, 3), key(1, 3), b"\x0a\x01"], others)
    sys.exit(1 if check.failed else 0)


if __name__ == "__main__":
    main()
