<div align="center">

<img src="packaging/samtux.svg" width="112" alt="">

# samtux

**Your Android phone in a Linux window, by cable or Wi-Fi.**

[Install](#install) · [Use](#use) · [Contribute](CONTRIBUTING.md) · [Português](README.pt-BR.md)

<img src="docs/window.png" width="300" alt="The samtux window: the phone's calculator, with the button strip on the right">

</div>

samtux mirrors and controls an Android phone. Turn on wireless debugging on the phone and the window
opens on the PC by itself; turn it off and the window closes.

It is a [scrcpy](https://github.com/Genymobile/scrcpy) client written from scratch in
[Blood](https://github.com/anomalyco/blood). The phone runs the official `scrcpy-server` 5.1, and
no app is installed on it.

- **Video:** H.264, H.265 or AV1, decoded by NVDEC, VAAPI or the CPU
- **Sound:** Opus, AAC, FLAC or PCM
- **Control:** mouse, keyboard and a clipboard shared both ways
- **No cable:** pair with a QR code, open automatically, and reconnect when the Wi-Fi drops
- **Button strip:** back, home, recent apps, volume and phone screen
- **Claude, if you want it:** let [Claude Code](https://claude.com/claude-code) use the phone while a
  button is on

> [!NOTE]
> samtux is experimental. So far it has been tested on one computer setup (CachyOS, x86-64) and one
> phone (Galaxy S25, Android 17). [Telling us how it runs on yours](https://github.com/SamHavocH/samtux/issues/new/choose)
> is a real contribution.

## Install

You need Linux on x86-64 and a phone with USB or wireless debugging. Sound and wireless pairing need
Android 11 or newer.

### Arch and derivatives

```bash
git clone https://github.com/SamHavocH/samtux.git
cd samtux/packaging/arch
makepkg -sic
```

The build downloads the Blood compiler (140 MB) and leaves it in the build folder.

### Other distributions

There is no package yet, but you can [build from source](CONTRIBUTING.md#set-up). samtux needs the
FFmpeg libraries in these exact major versions: libavcodec 63, libavutil 61 and libswresample 7. It
refuses to run with any other. Packages for more distributions are welcome.

## Use

### With a cable

Turn on USB debugging in the phone's developer options, plug it in and accept the prompt.

```bash
samtux                      # video, sound and control
samtux --turn-screen-off    # with the phone's own screen off
samtux --help               # every option and shortcut
```

### Without a cable

With the phone and the PC on the same network:

1. Run `samtux pair`. On the phone, go to Developer options > Wireless debugging > Pair device with
   QR code, and scan it. You only do this once.
2. Keep the PC listening: `systemctl --user enable --now samtux-watch`, or `samtux watch` in a
   terminal.
3. To get a button in the phone's quick settings, go to Developer options > Quick settings developer
   tiles and turn on "Wireless debugging".

If the connection drops, the picture dims and the window waits up to a minute for the phone. Turn that
off with `--no-reconnect`. To reopen a window you closed, turn the phone's button off and on, or run
`samtux`.

### Shortcuts

Hold left Alt or left Super:

| Key | Action | Key | Action |
|---|---|---|---|
| `H` | Home | `V` | Paste |
| `B` | Back | `↑` `↓` | Volume |
| `S` | Recent apps | `C` | Let Claude in, or stop it |
| `P` | Power | `Q` | Quit |
| `O` | Phone screen on or off | | |

Right click is back and middle click is home.

### Let Claude use the phone

This is optional and off until you turn it on. Register the server in Claude Code once:

```bash
claude mcp add --scope user phone -- samtux mcp
```

Then open the window and click the Claude button at the top of the strip, or press Alt+C. In a new
Claude Code session, ask for what you want.

- **The button is the lock.** Claude can read the screen, tap, type and open apps only while it is on.
  Turning it off or closing the window cuts access at once.
- **What Claude reads leaves your computer.** Screen content is sent to Claude, so turn the button off
  before opening anything private.
- **Watch it work.** Claude is told to ask before sending messages and to leave passwords and payments
  to you, but those are instructions, not a barrier. Text on the screen may also try to mislead it.

Reading the screen, tapping and typing plain text have been tried on a real phone. Swiping and pasting
text with accents or emoji have so far been tested only against the simulated one.

## If something goes wrong

| Problem | Try |
|---|---|
| No device found | Replug the cable, or run `adb kill-server` |
| The device is unauthorized | Unlock the phone and accept the debugging prompt |
| Several devices are connected | Pick one from `adb devices` with `samtux --serial SERIAL` |
| A decoder error | `samtux --decoder software` |
| The sound breaks up | `samtux --audio-buffer 120` |
| The window does not open by itself | `journalctl --user -u samtux-watch -n 30` |

Still stuck? [Open an issue](https://github.com/SamHavocH/samtux/issues/new/choose).

## Contribute

You do not need to know Blood to help: phone reports, packages and documentation all count.
[CONTRIBUTING.md](CONTRIBUTING.md) has the setup, the tests, which run without a phone, and ideas to
start from. [PROJECT.md](PROJECT.md) explains how the program works inside.

## License

[MIT](LICENSE), except `assets/scrcpy-server`, which belongs to Genymobile and Romain Vimont and is
under [Apache-2.0](assets/LICENSE.scrcpy-server). samtux is not affiliated with either, or with
Samsung or Anthropic.
