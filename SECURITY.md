# Security

samtux controls a phone, so security reports are taken seriously. Fixes go into the latest version on
`main`.

## Report a problem

Please report it [privately on GitHub](https://github.com/SamHavocH/samtux/security/advisories/new), not
in a public issue. Say what an attacker could do and how to reproduce it. English and Portuguese are
both fine.

Problems worth reporting include:

- Claude reading or using the phone while its button is off
- Another user of the computer reaching the phone through samtux's files or ports
- Data from the phone making samtux crash or run something it should not

Problems in the server that runs on the phone belong to
[scrcpy](https://github.com/Genymobile/scrcpy).

## Know the limits

- **Debugging gives full control.** Any computer you authorize over `adb` can control the phone, with or
  without samtux. Turn wireless debugging off when you are not using it.
- **Instructions are not a barrier.** Claude is told to ask before sending messages and to distrust what
  is on the screen, but only the button really stops it.
