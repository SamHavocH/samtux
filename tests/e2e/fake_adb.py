#!/usr/bin/env python3
"""Stands in for `adb` plus a phone running scrcpy-server 5.1.

`shell` serves the port given to `forward`: dummy byte, device name, codec id, then a portrait
clip, a rotation, and a landscape clip, encoded by the ffmpeg program. Control bytes received go
to $FAKE_ADB_DIR/control.bin and every adb command line to $FAKE_ADB_DIR/calls.txt.

Environment: FAKE_ADB_DIR (required), FAKE_FRAMES (per clip, default 30), FAKE_DELAY (seconds
before the "phone" listens), FAKE_CLIPBOARD (text the phone copies), FAKE_CUT=1 (hang up in the
middle of a packet), FAKE_GAP (seconds of silence after each clip).
"""
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time

DIR = os.environ["FAKE_ADB_DIR"]
FRAMES = int(os.environ.get("FAKE_FRAMES", "30"))
CODECS = {"h264": (b"h264", "libx264"), "h265": (b"h265", "libx265")}


def access_units(codec, size):
    """Encodes a test clip and yields (is_config, is_key, bytes) as MediaCodec would."""
    lib = CODECS[codec][1]
    extra = ["-x265-params", "log-level=none"] if lib == "libx265" else []
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=60",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:range=tv",
         "-frames:v", str(FRAMES), "-pix_fmt", "yuv420p", "-c:v", lib, "-preset", "ultrafast",
         "-tune", "zerolatency", "-g", "15", *extra, "-bsf:v",
         ("h264" if codec == "h264" else "hevc") + "_metadata=aud=insert", "-f",
         "h264" if codec == "h264" else "hevc", "-"],
        stdout=subprocess.PIPE, check=True).stdout
    nals = [n for n in re.split(rb"\x00\x00\x00?\x01", raw) if n]
    kind = (lambda n: n[0] & 31) if codec == "h264" else (lambda n: (n[0] >> 1) & 63)
    aud, params, keys = (9, {7, 8}, {5}) if codec == "h264" else (35, {32, 33, 34}, {19, 20, 21})
    unit = []
    config_sent = False
    for n in [*nals, bytes([9 if codec == "h264" else 70, 1])]:
        if kind(n) != aud:
            unit.append(n)
            continue
        if unit:
            join = lambda ns: b"".join(b"\x00\x00\x00\x01" + x for x in ns)
            head = [x for x in unit if kind(x) in params]
            body = [x for x in unit if kind(x) not in params]
            if head and not config_sent:
                config_sent = True
                yield True, False, join(head)
            yield False, any(kind(x) in keys for x in body), join(body)
        unit = []


def serve(port, options):
    time.sleep(float(os.environ.get("FAKE_DELAY", "0.3")))
    codec = options.get("video_codec", "h264")
    listener = socket.create_server(("127.0.0.1", port))
    video, _ = listener.accept()
    video.sendall(b"\0")
    control = None
    if options.get("control") != "false":
        control, _ = listener.accept()

        def record():
            with open(f"{DIR}/control.bin", "wb", buffering=0) as f:
                while data := control.recv(4096):
                    f.write(data)
        threading.Thread(target=record, daemon=True).start()
        if text := os.environ.get("FAKE_CLIPBOARD"):
            control.sendall(b"\0" + struct.pack(">I", len(text.encode())) + text.encode())
    video.sendall(b"Fake Phone".ljust(64, b"\0") + CODECS[codec][0])
    pts = 0
    try:
        for size in ("720x1600", "1600x720"):
            width, height = map(int, size.split("x"))
            video.sendall(struct.pack(">III", 0x80000000, width, height))
            for is_config, is_key, data in access_units(codec, size):
                flags = (1 << 62) if is_config else pts | ((1 << 61) if is_key else 0)
                video.sendall(struct.pack(">QI", flags, len(data)))
                if os.environ.get("FAKE_CUT") and is_key:
                    video.sendall(data[: len(data) // 2])
                    return
                video.sendall(data)
                if not is_config:
                    pts += 16_667
                    time.sleep(1 / 60)
            time.sleep(float(os.environ.get("FAKE_GAP", "0")))
        time.sleep(0.3)
    except (BrokenPipeError, ConnectionResetError):
        pass


def main():
    args = sys.argv[1:]
    with open(f"{DIR}/calls.txt", "a") as f:
        f.write(" ".join(args) + "\n")
    if args == ["devices"]:
        print("List of devices attached\nFAKE0001\tdevice\n")
        return
    args = args[2:]  # -s SERIAL
    if args[0] == "forward" and args[1] != "--remove":
        with open(f"{DIR}/port", "w") as f:
            f.write(args[1].removeprefix("tcp:"))
    elif args[0] == "shell":
        options = dict(a.split("=", 1) for a in args if "=" in a)
        with open(f"{DIR}/port") as f:
            serve(int(f.read()), options)


main()
