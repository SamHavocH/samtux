#!/usr/bin/env python3
"""Stands in for `adb` plus a phone running scrcpy-server 5.1.

`shell` serves the port given to `forward`: dummy byte, device name, codec id, then a portrait
clip, a rotation, and a landscape clip, encoded by the ffmpeg program. Control bytes received go
to $FAKE_ADB_DIR/control.bin and every adb command line to $FAKE_ADB_DIR/calls.txt.

Environment: FAKE_ADB_DIR (required), FAKE_SESSIONS (the phone disappears after this many), FAKE_FRAMES (per clip, default 30), FAKE_DELAY (seconds
before the "phone" listens), FAKE_CLIPBOARD (text the phone copies), FAKE_CUT=1 (hang up in the
middle of a packet), FAKE_GAP (seconds of silence after each clip), FAKE_NO_SOUND=1 (the phone
cannot capture sound), FAKE_SOUND_GAP=1 (the sound pauses for 300 ms after one second).

The sound is a 440 Hz tone on the left and 1000 Hz on the right.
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
CODECS = {"h264": (b"h264", "libx264"), "h265": (b"h265", "libx265"),
          "av1": (b"\0av1", "libaom-av1")}


def av1_units(size):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=60", "-frames:v", str(FRAMES),
         "-pix_fmt", "yuv420p", "-c:v", "libaom-av1", "-usage", "realtime", "-cpu-used", "8", "-row-mt", "1",
         "-lag-in-frames", "0", "-g", "15", "-b:v", "4M", "-f", "ivf", "-"], stdout=subprocess.PIPE, check=True).stdout
    # The `av1C` record that a real phone sends first; it is not decodable.
    yield True, False, b"\x81\x08\x0c\x00"
    raw = raw[32:]
    i = 0
    while raw:
        n = struct.unpack("<I", raw[:4])[0]
        yield False, i % 15 == 0, raw[12:12 + n]
        raw = raw[12 + n:]
        i += 1


def access_units(codec, size):
    """Encodes a test clip and yields (is_config, is_key, bytes) as MediaCodec would."""
    if codec == "av1":
        yield from av1_units(size)
        return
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


def ogg_packets(raw):
    """Splits an Ogg file with one stream into its packets."""
    packet = b""
    while raw:
        assert raw[:4] == b"OggS"
        lacing = raw[27:27 + raw[26]]
        at = 27 + raw[26]
        for n in lacing:
            packet += raw[at:at + n]
            at += n
            if n < 255:
                yield packet
                packet = b""
        raw = raw[at:]


def sound(codec, seconds=20):
    """Answers (config or None, packets, frames in each packet) as MediaCodec would make them."""
    out = {"opus": ["-c:a", "libopus", "-b:a", "128k", "-f", "ogg"], "aac": ["-c:a", "aac", "-f", "adts"],
           "flac": ["-c:a", "flac", "-sample_fmt", "s16", "-frame_size", "4096", "-f", "ogg"],
           "raw": ["-f", "s16le"]}[codec]
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
         f"aevalsrc=0.5*sin(2*PI*440*t)|0.5*sin(2*PI*1000*t):s=48000:d={seconds}", *out, "-"],
        stdout=subprocess.PIPE, check=True).stdout
    if codec == "raw":
        return None, [raw[i:i + 4096] for i in range(0, len(raw), 4096)], 1024
    if codec == "aac":
        packets = []
        while raw:
            size = (raw[3] & 3) << 11 | raw[4] << 3 | raw[5] >> 5
            packets.append(raw[7:size])
            raw = raw[size:]
        return b"\x11\x90", packets, 1024
    packets = list(ogg_packets(raw))
    if codec == "opus":
        return packets[0], packets[2:], 960
    return packets[0][17:], [p for p in packets if p[0] == 0xff], 4096


def play(sock, codec):
    ids = {"opus": b"opus", "aac": b"\0aac", "flac": b"flac", "raw": b"\0raw"}
    try:
        if os.environ.get("FAKE_NO_SOUND"):
            sock.sendall(b"\0\0\0\0")
            return
        config, packets, frames = sound(codec)
        sock.sendall(ids[codec])
        if config:
            sock.sendall(struct.pack(">QI", 1 << 62, len(config)) + config)
        start = time.monotonic()
        for i, p in enumerate(packets):
            at = i * frames / 48000
            if os.environ.get("FAKE_SOUND_GAP") and at > 1:
                at += 0.3
            time.sleep(max(0, start + at - time.monotonic()))
            sock.sendall(struct.pack(">QI", int(at * 1e6) | 1 << 61, len(p)) + p)
    except OSError:
        pass


def serve(port, options):
    time.sleep(float(os.environ.get("FAKE_DELAY", "0.3")))
    codec = options.get("video_codec", "h264")
    listener = socket.create_server(("127.0.0.1", port))
    video, _ = listener.accept()
    video.sendall(b"\0")
    if options.get("audio") != "false":
        audio, _ = listener.accept()
        threading.Thread(target=play, args=(audio, options["audio_codec"]), daemon=True).start()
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
        # After FAKE_SESSIONS connections the phone is gone.
        with open(f"{DIR}/calls.txt") as f:
            used = sum(" shell " in line for line in f)
        gone = used >= int(os.environ.get("FAKE_SESSIONS", "1000"))
        print("List of devices attached\n" + ("" if gone else "FAKE0001\tdevice\n"))
        return
    args = args[2:]  # -s SERIAL
    if args[0] == "forward" and args[1] != "--remove":
        with open(f"{DIR}/port", "w") as f:
            f.write(args[1].removeprefix("tcp:"))
    elif args[0] == "shell" and len(args) == 2 and "app_process" not in args[1]:
        if args[1] == "wm size":
            print("Physical size: 1440x3200")
        elif "uiautomator" in args[1]:
            print('<hierarchy><node text="" package="fake.app" bounds="[0,0][1440,3200]"><node text="Enviar &amp; sair" '
                  'package="fake.app" clickable="true" bounds="[100,200][300,400]" /></node></hierarchy>')
    elif args[0] == "shell":
        options = dict(a.split("=", 1) for a in args if "=" in a)
        with open(f"{DIR}/port") as f:
            serve(int(f.read()), options)


main()
