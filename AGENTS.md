This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).

Read `PROJECT.md` first: protocol, layout and the project's rules.
- Finish with `blood check`, `blood test`, `blood build -o build/bscrcpy` and `tests/e2e/run.py`.
- `std.Unsafe` is used only in `src/ffi/`; `src/protocol/` and `src/ui/` stay free of `needs`.
- Test a protocol change with simulated bytes before trying a phone.
