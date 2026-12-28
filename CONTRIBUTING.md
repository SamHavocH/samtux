# Contributing to samtux

Thank you for helping! Issues and pull requests are welcome in English or Portuguese.

## Ways to help

**Without writing code**

- Report how samtux runs on your phone, GPU and desktop, including when everything works
- Try `samtux pair` and tell us whether your phone reads the QR code
- Improve the documentation

**With code or packaging**

- Packages for other distributions
- Support for other major versions of FFmpeg (see rule 4 in [PROJECT.md](PROJECT.md#rules))
- Sending a file to the phone by dropping it on the window
- Opening one app in a window of its own, using scrcpy's virtual displays
- An option to turn wireless debugging off when the window closes

Small fixes can go straight to a pull request. For anything bigger, open an issue first so we can agree
on the approach before you spend time on it.

## Set up

You need Linux on x86-64, Blood **0.0.25**, `clang`, `lld`, SDL2, `adb`, `qrencode` and FFmpeg with
libavcodec 63, libavutil 61 and libswresample 7. The end-to-end tests also use Python 3, a C compiler
and the `ffmpeg` program with libx264, libx265 and libaom.

On Arch:

```bash
sudo pacman -S --needed git clang lld gcc python ffmpeg sdl2-compat android-tools qrencode
```

Blood is young and changes between releases, so install the version the project uses:

```bash
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.25
export PATH="$HOME/.blood/bin:$PATH"      # fish: fish_add_path ~/.blood/bin
```

Then build and run:

```bash
git clone https://github.com/SamHavocH/samtux.git
cd samtux
mkdir -p build && blood build -o build/samtux
./build/samtux
```

Run it from the project folder, where it finds `assets/scrcpy-server`. Elsewhere, pass `--server FILE`.

New to Blood? `blood guide` introduces the language, and `blood guide list` shows every topic.

## Test

No phone is needed, and no window opens:

```bash
blood check                       # types and ownership
blood test                        # unit and property tests
blood build -o build/samtux       # the next command tests this binary
tests/e2e/run.py                  # the whole program against a simulated phone, about a minute
```

`tests/e2e/run.py` decodes on the CPU. With the right GPU, add the others:
`tests/e2e/run.py software nvdec vaapi`.

If `blood check` complains about a symbolic link in `packaging/arch/src`, that folder was left by `makepkg`.
Delete it, or build the package with `makepkg -sic`, which cleans up.

`blood lint` currently prints some style advice. That is expected; just avoid adding more.

If your change touches the connection, the picture, the sound or the controls, please try it on a real
phone too, and say in the pull request which one. If you cannot, say so and someone else can try.

## Find your way around

[PROJECT.md](PROJECT.md) has the architecture, the protocol and the reasons behind the odd parts.

| To change | Look in |
|---|---|
| An option or an error message | `src/main.blood` |
| Shortcuts, mouse and geometry | `src/ui/` |
| The button strip | `src/ui/toolbar.blood` |
| What is sent to or read from the phone | `src/protocol/` |
| Connection, pairing and automatic opening | `src/adb/`, `src/pair.blood`, `src/watch.blood` |
| Decoding and sound | `src/decoder/`, `src/audio/` |
| What Claude can do | `src/mcp.blood`, `src/agent/` |

## Rules for the code

1. Use `std.Unsafe` only inside `src/ffi/`.
2. Keep `src/protocol/` and `src/ui/` pure: no function there declares `needs`.
3. Test every protocol change with simulated bytes in `tests/` before trying a phone.
4. Write code and comments in English. Text shown in the window and in notifications needs English
   **and** Portuguese.
5. Update both `README.md` and `README.pt-BR.md` when something changes for the person using samtux.

## Send a pull request

1. Fork the repository and create a branch from `main`.
2. Keep each pull request to one subject, with tests for what changed.
3. Run the four commands under [Test](#test).
4. Describe what changed, why, and how you tested it.

Contributions made with AI tools are fine. Read and understand what you send, and answer for it as your
own.

## Before you post

Logs and screenshots can reveal your phone's serial number, your network address, messages and
notifications. Check them and remove what is private.

Found a security problem? Do not open an issue; see [SECURITY.md](SECURITY.md).

By contributing, you agree that your work is released under the project's [MIT license](LICENSE).
