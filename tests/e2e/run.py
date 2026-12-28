#!/usr/bin/env python3
"""End-to-end check of the built binary against fake_adb.py, without a phone or a visible window.

Usage: tests/e2e/run.py [software|nvdec|vaapi ...]   (default: software)
Needs ffmpeg with libx264/libx265/libaom and a C compiler.
"""
import json
import math
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = pathlib.Path(tempfile.mkdtemp(prefix="bscrcpy-e2e-"))
PORT = "27998"
PROGRAM = os.environ.get("BSCRCPY", ROOT / "build/bscrcpy")


def run(*args, **env):
    for name in ("control.bin", "calls.txt"):
        (WORK / name).unlink(missing_ok=True)
    return subprocess.run(
        [PROGRAM, "--adb", HERE / "fake_adb.py", "--port", PORT, "--no-reconnect", "--no-toolbar", *args], cwd=ROOT,
        env={**os.environ, "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy", "FAKE_ADB_DIR": str(WORK), **env},
        capture_output=True, text=True, timeout=60)


def reconnecting():
    """Loses the phone twice; it comes back once, too soon to be worth a message. The window is then closed from outside."""
    for name in ("control.bin", "calls.txt"):
        (WORK / name).unlink(missing_ok=True)
    p = subprocess.Popen(
        [PROGRAM, "--adb", HERE / "fake_adb.py", "--port", PORT, "--decoder", "software"], cwd=ROOT, text=True,
        env={**os.environ, "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy", "FAKE_ADB_DIR": str(WORK),
             "FAKE_SESSIONS": "2"}, stderr=subprocess.PIPE)
    said = ""
    while "reconnecting" not in said and (line := p.stderr.readline()):
        said += line
    time.sleep(2)
    alive = p.poll() is None
    p.terminate()
    return alive, p.wait(10), said + p.stderr.read()


def buttons_and_claude(inject):
    """Clicks every button, then uses the phone through `bscrcpy mcp` until the window closes."""
    runtime = WORK / "runtime"
    runtime.mkdir(exist_ok=True)
    env = {**os.environ, "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy", "FAKE_ADB_DIR": str(WORK),
           "XDG_RUNTIME_DIR": str(runtime), "FAKE_FRAMES": "300", "FAKE_GAP": "20"}
    mcp = subprocess.Popen([PROGRAM, "mcp", "--adb", HERE / "fake_adb.py"], cwd=ROOT, env=env, text=True,
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    count = 0

    def ask(method, **params):
        nonlocal count
        count += 1
        mcp.stdin.write(json.dumps({"jsonrpc": "2.0", "id": count, "method": method, "params": params}) + "\n")
        mcp.stdin.flush()
        reply = json.loads(mcp.stdout.readline())
        assert reply["id"] == count, reply
        return reply["result"]

    def use(tool, **arguments):
        r = ask("tools/call", name=tool, arguments=arguments)
        return r.get("isError", False), r["content"][0].get("text")

    hello = ask("initialize", protocolVersion="2025-06-18", capabilities={})
    mcp.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    names = {t["name"] for t in ask("tools/list")["tools"]}
    check("mcp introduces itself", hello["serverInfo"]["name"] == "bscrcpy" and "phone_tap" in names, (hello, names))
    refused = [use("phone_screen"), use("phone_tap", x=1, y=1)]
    check("without a window Claude gets nothing", all(e and "not shared" in t for e, t in refused), refused)

    (WORK / "control.bin").unlink(missing_ok=True)
    window = subprocess.Popen([PROGRAM, "--adb", HERE / "fake_adb.py", "--port", PORT, "--decoder", "software"], cwd=ROOT,
                              env={**env, "LD_PRELOAD": str(inject), "INJECT_BUTTONS": "1"}, stderr=subprocess.PIPE)
    allowed = runtime / "bscrcpy/allowed"
    for _ in range(100):  # the first picture comes before the clicks
        if allowed.exists():
            break
        time.sleep(0.1)
    key = lambda code: [struct.pack(">BBIII", 0, action, code, 0, 0) for action in (0, 1)]
    msgs = control_messages((WORK / "control.bin").read_bytes())
    check("every button does its job", msgs == [b"\x0a\x00", *key(25), *key(24), *key(187), *key(3), *key(4)], msgs)

    seen = use("phone_screen")
    check("Claude reads the screen", seen == (False, 'app: fake.app\n200,300 "Enviar & sair" [tappable]\n'), seen)
    done = [use("phone_tap", x=200, y=300), use("phone_swipe", x1=700, y1=2000, x2=700, y2=1000, ms=200),
            use("phone_type", text="oi, Ana"), use("phone_type", text="até já 👍"), use("phone_key", key="enter")]
    wrong = [use("phone_tap", x=5000, y=1), use("phone_tap"), use("phone_open_app", package="a.b; reboot"), use("nada")]
    check("mistakes are refused", all(e for e, _ in wrong), wrong)
    new = control_messages((WORK / "control.bin").read_bytes())[len(msgs):]
    touch = [struct.unpack(">BBQiiHHHII", m) for m in new if m[0] == 2]
    tap, drag = touch[:2], touch[2:]
    check("Claude's tap lands in the picture's own pixels",
          [t[1:7] for t in tap] == [(a, 2**64 - 2, 100, 150, 720, 1600) for a in (0, 1)], tap)
    check("Claude's drag is paced and whole", len(drag) > 8 and drag[0][1:5] == (0, 2**64 - 2, 350, 1000)
          and drag[-1][1:5] == (1, 2**64 - 2, 350, 500), drag)
    rest = [m for m in new if m[0] != 2]
    check("Claude types, pastes and presses Enter", all(d == (False, "done") for d in done) and rest == [
        b"\x01\0\0\0\x07oi, Ana", b"\x09" + bytes(8) + b"\x01" + struct.pack(">I", len("até já 👍".encode())) + "até já 👍".encode(),
        *key(66)], (done, rest))
    window.terminate()
    window.wait(10)
    late = use("phone_key", key="home")
    check("closing the window shuts Claude out", late[0] and not allowed.exists(), late)
    mcp.stdin.close()
    check("mcp ends with its client", mcp.wait(5) == 0)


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


def level(samples, hertz):
    """Amplitude of one tone in a list of samples (Goertzel's sum, done directly)."""
    w = 2 * math.pi * hertz / 48000
    re_, im = (sum(s * f(w * i) for i, s in enumerate(samples)) for f in (math.cos, math.sin))
    return 2 * math.hypot(re_, im) / len(samples)


def heard(**env):
    """Runs a mirror whose sound card is a file; answers the run and the two channels."""
    pcm = WORK / "sound.raw"
    pcm.unlink(missing_ok=True)
    args = env.pop("args", [])
    r = run("--decoder", "software", *args, SDL_AUDIODRIVER="disk", SDL_AUDIO_DISK_OUTPUT_FILE=str(pcm),
            SDL_DISKAUDIOFILE=str(pcm), FAKE_FRAMES="120", **env)
    raw = pcm.read_bytes() if pcm.exists() else b""
    flat = struct.unpack(f"<{len(raw) // 4}f", raw[:len(raw) // 4 * 4])
    return r, flat[0::2], flat[1::2]


def main():
    r = run("--probe")
    check("probe reads both sessions", "video: 720x1600" in r.stdout and "video: 1600x720" in r.stdout
          and "60 frames, 4 key" in r.stdout and r.returncode == 0, r)
    calls = (WORK / "calls.txt").read_text()
    check("tunnel is removed", f"forward --remove tcp:{PORT}" in calls, calls)

    for decoder in sys.argv[1:] or ["software"]:
        for codec in ("h264", "h265", "av1"):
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

    for codec in ("opus", "aac", "flac", "raw"):
        r, left, right = heard(args=["--audio-codec", codec])
        # Whole periods of both tones, short enough to forgive the correction of the card's clock.
        parts = [(left[i:i + 1200], right[i:i + 1200]) for i in range(48000, 144000, 2400)]
        levels = [[level(c, hz) for c in part for hz in (440, 1000)] for part in parts if len(part[1]) == 1200]
        got = [round(f(x[i] for x in levels), 3) for i, f in enumerate((min, max, max, min))] if len(levels) == 40 else []
        said = re.search(r"([\d.]+) s of sound, (\d+) ms dropped, (\d+) gaps", r.stderr)
        check(f"sound {codec}: each tone in its channel, unbroken {got}",
              r.returncode == 0 and got and abs(got[0] - 0.5) < 0.03 and got[1] < 0.03 and got[2] < 0.03
              and abs(got[3] - 0.5) < 0.03 and said and float(said[1]) > 2 and said[2] == said[3] == "0", r)
    r, _, _ = heard(FAKE_SOUND_GAP="1")
    check("a pause in the sound is survived", "1 gaps" in r.stderr and " 0 ms dropped" in r.stderr, r)
    r = run("--decoder", "software", FAKE_NO_SOUND="1")
    check("a phone without sound still mirrors", "no sound: the device cannot capture" in r.stderr
          and "60 decoded" in r.stderr and r.returncode == 0, r)
    r = run("--decoder", "software", SDL_AUDIODRIVER="nonsense")
    check("a computer without sound still mirrors", "no sound card" in r.stderr
          and "60 decoded" in r.stderr and r.returncode == 0, r)
    r = run("--decoder", "software", "--no-audio")
    check("--no-audio", "sound" not in r.stderr and "audio=false" in (WORK / "calls.txt").read_text()
          and "60 decoded" in r.stderr, r)

    alive, code, said = reconnecting()
    check("the window survives a lost connection and goes on when the phone is back",
          alive and code == 0 and "connected again" not in said and "120 decoded" in said, (alive, code, said))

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
    buttons_and_claude(so)
    sys.exit(1 if check.failed else 0)


if __name__ == "__main__":
    main()
