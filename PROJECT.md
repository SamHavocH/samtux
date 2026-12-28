# How samtux works

> **Status:** experimental
> **Language:** Blood 0.0.25
> **Target:** Linux x86-64
> **Approach:** a native client that talks to the official `scrcpy-server` **5.1** over adb

The server, which captures and encodes on Android, is the official binary. This project is the Linux
side: driving adb, demuxing, decoding with FFmpeg, the SDL2 window, sound, keyboard, mouse and
clipboard.

To set up and send changes, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Architecture

```text
 adb push / forward / shell          TCP 127.0.0.1:27183 (adb tunnel)
        src/adb/                      video │           ▲ control
            │                               ▼           │
            │                     src/protocol/  (pure, no `needs`)
            ▼                               │           ▲
  scrcpy-server on Android                  ▼           │
                              src/decoder/ ─► src/ffi/ffmpeg   src/ui/ (pure)
                                                  │             ▲
                                                  ▼             │ events
                                            src/ffi/sdl2 ───────┘
```

Sound takes the same path through a second socket: `src/protocol/` → `src/audio/` → `src/ffi/sound`
(FFmpeg, libswresample and SDL2's audio queue).

`src/mirror.blood` is the loop: a single thread alternates between the sockets (`std.sys.Poll`, waiting
at most 4 ms) and the window.

| Path | Role |
|---|---|
| `package.blood` | manifest (Blood has no `blood.toml`), C symbols and libraries |
| `src/main.blood` | command line, error messages, putting the services together |
| `src/mirror.blood` | the mirroring loop and `--probe` |
| `src/pair.blood`, `src/watch.blood` | QR pairing and automatic opening |
| `src/notice.blood` | messages to the person: terminal and notifications |
| `src/mcp.blood`, `src/agent/` | the MCP server, and the gate that lets Claude in |
| `src/adb/` | the `Adb` service, choosing the device, the session's life cycle |
| `src/protocol/` | headers, incremental demuxer, control messages |
| `src/audio/` | sound channel, player and latency regulator (the regulator is pure) |
| `src/ffi/` | FFmpeg, libswresample and SDL2; the only place that uses `std.Unsafe` |
| `src/decoder/` | choosing the decoder and joining the config packet |
| `src/ui/` | geometry, decoding `SDL_Event`, shortcuts, the button strip |
| `tests/*_tests.blood` | unit and property tests |
| `tests/e2e/` | simulated phone and end-to-end runner |
| `packaging/` | Arch `PKGBUILD`, systemd service, menu entry and icon |

## Protocol (scrcpy 5.1)

scrcpy's protocol is internal and changes between versions; the server refuses a client of another
version. When updating `assets/scrcpy-server`, update `SERVER_VERSION` and check `app/src/demuxer.c` and
`app/src/control_msg.c` again, from the same tag.

1. The client opens the video socket and the server sends **one byte**, `0x00`. `adb forward` accepts
   connections even with nobody listening, so only that byte proves that the server is up.
2. The client opens the **audio** and **control** sockets, in that order and only if they were asked
   for. The server goes on only after it has every socket.
3. Video socket: the **name** (64 bytes, padded with `\0`) and the **codec id** (`u32` BE).
4. 12-byte headers, in a loop:
   * **Session** (bit 63 = 1): width and height, `u32` BE, at bytes 4 and 8. It comes at the start and
     **on every rotation**. It has no payload.
   * **Media** (bit 63 = 0): bit 62 = config, bit 61 = keyframe, bits 0..60 = PTS in µs; then a `u32` BE
     with the size, and the payload.

Audio socket: only the **codec id** (`u32` BE; 0 = the device cannot capture, 1 = encoder error) and
media headers. Always 48 kHz stereo. The config packet is ignored, as in the official client.

Control: `INJECT_KEYCODE` 0, `INJECT_TEXT` 1, `INJECT_TOUCH_EVENT` 2, `INJECT_SCROLL_EVENT` 3,
`BACK_OR_SCREEN_ON` 4, `SET_CLIPBOARD` 9, `SET_DISPLAY_POWER` 10. The device answers on the same socket
(clipboard, acknowledgement).

> Descriptions of v2.x do not apply: there, bit 63 was config, bit 62 was keyframe, and the resolution
> came only once, next to the codec id.

## Sound

- The phone's clock and the PC's drift apart. `src/audio/regulator.blood` measures the average level of
  the queue and stretches or shrinks the sound by up to 2% (`swr_set_compensation`) to keep the delay at
  `--audio-buffer`: 50 ms, or 120 ms with FLAC, whose blocks last 85 ms.
- A sound failure never takes the video down. The socket is still read and thrown away, because the
  server ends the whole session if one socket fills up.
- `--probe`, `--screenshot` and `--no-audio` do not capture sound. Otherwise the phone is silent while
  mirroring, unless `--audio-dup` is given (Android 13+).

## Without a cable

- `samtux pair` shows the QR `WIFI:T:ADB;S:<name>;P:<password>;;`, drawn by `qrencode`. The phone that
  reads it announces `_adb-tls-pairing._tcp` under that name, and then `adb pair` is enough. From then on
  the adb server reconnects by itself whenever the phone shows up on the network.
- `samtux watch` follows `host:track-devices` on the adb server. When a phone arrives over Wi-Fi with its
  screen on, it starts another samtux process and waits for it. The screen being on tells a tap on the
  button from a phone that came back to the network by itself.
- The same phone on cable and Wi-Fi counts as one, and the cable is preferred.

## Lost connection

- The window outlives the session: `mirror` swaps the `Session` and keeps the `Mirror`. The decoder
  starts again.
- Over Wi-Fi, a connection can die without closing. After 4 s without any data (15 s without sound),
  samtux asks the phone whether it is alive and, if not, tells adb to drop the connection.
- Button turned off: the phone's port refuses the connection, and the window closes. Out of reach: nobody
  answers, and the window waits up to a minute.
- Exit code 3 tells `watch` that the phone went away; 0, that the person closed the window.

## Button strip and Claude

- `src/ui/toolbar.blood` draws the strip in memory, without fonts or files; `Screen.set_bar` uploads it.
- `samtux mcp` is an MCP server on stdin/stdout. It reads the screen with `uiautomator` and `screencap`,
  through adb.
- Taps, keys and text go through the window, by way of two files in `$XDG_RUNTIME_DIR/samtux`, which only
  the user can read: `allowed` exists while the button is on; `request` is one action, removed when done.
- Text outside ASCII is pasted through the phone's clipboard. A line break never becomes Enter.
- The server's instructions tell Claude to confirm before sending messages and to treat what is on the
  screen as other people's content. That is guidance; the real lock is the button.

## Rules

1. `std.Unsafe` is **used** only in `src/ffi/`. `main` has to name it in a `provide`, because the
   language allows it to be granted nowhere else, but does nothing with it.
2. `src/protocol/` and `src/ui/` are pure: no function has `needs`.
3. Sockets, the `adb` process, the decoder and the window are `linear` and closed with
   `defer`/`errdefer`.
4. The layouts of `AVPacket`, `AVFrame` and `AVCodecContext` were checked against libavcodec **63**,
   libavutil **61** and libswresample **7**. `Codec.open` and `Sound.open` refuse any other major version;
   when migrating, check every `offsetof` again.
5. GPU decoding uses the native decoder with `hw_device_ctx`. Do not use the `*_cuvid` decoders: they
   hold frames back and break when the screen rotates.
6. AV1's config packet (`av1C`) is not part of the stream and does not go to the decoder. FFmpeg's AV1
   decoder cannot change resolution on the GPU, so `VideoDecoder.new_session` reopens it every session.

## Tested on a real phone

One phone so far: Galaxy S25, Android 17, December 2026.

- [x] H.264, H.265 and AV1 on CPU, NVDEC and VAAPI, with rotation
- [x] Sound in all four codecs
- [x] Touch, text, clipboard and phone screen off
- [x] Automatic opening, closing and reconnection over Wi-Fi
- [x] Claude reading the screen, tapping, typing plain text and deleting
- [ ] Reading the QR code of `samtux pair`
- [ ] Claude swiping, and pasting text with accents or emoji

## Bundled server

`assets/scrcpy-server` is the official `scrcpy-server-v5.1` (Apache-2.0, text in
`assets/LICENSE.scrcpy-server`), SHA-256
`7adb82c9634e015df3b34d7eef44a2a0fde4cd2a5d302a886e438e47f15c1739`.
