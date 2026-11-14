---
name: sudo-request
description: Route privileged commands through sudo-request, it's a agent compatible sudo wrapper the user can approve directly.
---

# sudo-request

Use `sudo-request` instead of raw `sudo` for privileged commands. Normal
requests may wait for approval in the daemon terminal; never answer or
automate its prompt. Report denials and stop. Stdin, output, and exit codes
pass through.

```sh
sudo-request COMMAND [ARGS...]
sudo-request -u COMMAND [ARGS...]   # run as user, sudo is unlocked inside ("paru" needs this as example)
sudo-request -p -weird-flag         # -p: pass dash-leading commands verbatim
```

Only the first argument is parsed as options; use `-s` by itself. Other
arguments go to the command (`sudo-request cmd -u` passes `-u` to `cmd`).

## Phrase access — strict gate

Use any `-s` operation only when the user explicitly says they cannot
reach their device (for example, while travelling) but still wants
privileged work done. Do not use it for convenience or routine status
checks. Phrase lists must be preconfigured, and the user must provide the
phrase for the requested action. Each phrase works once, even if the
operation fails. Never ask for the sudo password or generate phrases.

- `sudo-request -s pull` reads settings and remaining phrase counts; it
  needs no phrase, but is still covered by the gate.
- `sudo-request -s set SETTING VALUE PHRASE` changes one runtime setting
  (`SETTING`: `auto_accept` or `keep_sudo`; `VALUE`: `on` or `off`) and
  needs a settings phrase. `auto_accept on` approves all ordinary requests
  until switched off or daemon exit; use it only with explicit authorization.
- `sudo-request -s passphrase PHRASE` refreshes sudo's ticket; it runs no
  command and approves no requests. The ticket lasts for sudo's timeout
  unless `keep_sudo` is on. Unattended requests also need separate
  authorization to turn on `auto_accept`.
- If phrases are not set up, tell the user to press `g` in the daemon
  terminal. Setup requires GnuPG (`gpg`); the user handles it.

Phrase arguments may appear in process listings or shell history; never
echo or log them. Do not edit config files or start/stop the daemon. Root
ownership protects the executable, not the config or daemon from a same-UID
agent; use a separate OS account or isolation boundary for untrusted agents.
If no terminal emulator is found, tell the user.
