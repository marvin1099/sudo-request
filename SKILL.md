---
name: sudo-request
description: "Sudo and root access on this machine: load before installing system-wide, changing system services or protected files, or requesting sudo authentication. Prefer sudo-request so the user can approve the exact command in their terminal."
---

# sudo-request

1. When an authorized command needs elevation, check `command -v sudo-request`.
   If available, use it before asking for a sudo password or trying another
   elevation method. Follow the active harness instructions if it is unavailable.
2. Send the exact command and arguments. If approval is pending, tell the user
   to check the `sudo-request` terminal and wait for that request's result.
   The user answers the daemon prompt. If they deny the request, report it and stop.
3. Check the command's exit status and verify the requested result. Stdin,
   output, and exit codes pass through.

```sh
sudo-request COMMAND [ARGS...]
sudo-request -u COMMAND [ARGS...]   # for commands like paru that run as the user and call sudo
sudo-request -p -n true            # -p: pass remaining arguments to sudo
sudo-request -p -- ./-weird-flag   # use sudo's `--` for a dash-leading command
```

Only the first argument is parsed as options; use `-s` by itself. `-p`
passes remaining arguments to sudo verbatim, but requests still go through
the daemon's approval flow. Other arguments go to the command
(`sudo-request cmd -u` passes `-u` to `cmd`).
The exact forms `sudo-request -p -h`, `sudo-request -p --help`, and
`sudo-request -p -V` call sudo directly for help or version information.
If the running daemon predates sudo passthrough support, other `-p` requests
fail safely with a restart-daemon message rather than running unprivileged.

## Special access — strict gate

Use any `-s` operation only when the user explicitly says they cannot
reach their device (for example, while travelling) but still wants
privileged work done. Do not use it for convenience or routine status
checks. Phrase forms require preconfigured lists; the user supplies each
phrase. Each phrase works once, even if the operation fails. For phrase
setup, the user enters their sudo password in the daemon terminal and
generates their own phrases. For remote password-file access, follow the
secure capture instructions below; never ask for the password in ordinary
chat.

- `sudo-request -s pull` reads settings and remaining phrase counts; it
  needs no phrase, but is still covered by the gate. It also checks live
  sudo status via `sudo -n -v`, which may refresh the ticket timeout.
- `sudo-request -s set SETTING VALUE PHRASE` changes one runtime setting
  (`SETTING`: `auto_accept` or `keep_sudo`; `VALUE`: `on` or `off`) and
  needs a settings phrase. `auto_accept on` approves all ordinary requests
  including ones already waiting at an approval prompt, until switched off
  or daemon exit; use it only with explicit authorization.
- `sudo-request -s set SETTING VALUE --password-file FILE` is an alternative
  that authenticates the user's sudo credential before changing the runtime
  setting. It runs no command and does not change persistent/system settings.
  `sudo-request -s passphrase PHRASE` instead expects a generated one-use
  phrase, not the user's raw sudo password.
- `sudo-request -s passphrase PHRASE` refreshes sudo's ticket; it runs no
  command and approves no requests. The ticket lasts for sudo's timeout
  unless `keep_sudo` is on. `-s password-file FILE` also only refreshes the
  ticket; it does not approve queued/future requests by itself. Remind the
  user that unlocking alone leaves local approval prompts in place.
- Only if the user explicitly authorizes unattended approvals while away,
  enable `auto_accept` with an authorized settings phrase or
  `sudo-request -s set auto_accept on --password-file FILE`. The file form
  authenticates the password and enables approval bypass for all ordinary
  requests handled by this daemon until switched off or daemon exit. If
  `keep_sudo` is off and the work may outlast sudo's timeout, separately
  authorize `sudo-request -s set keep_sudo on --password-file FILE` too.
  Enabling `auto_accept` also approves ordinary requests already waiting at
  an approval prompt. After the authorized work, turn `auto_accept` off
  (and restore `keep_sudo` if you changed it) and delete any temporary
  password file.
- For both password-file forms, use only a path the user explicitly provides
  or one returned by the harness's secure password-capture-to-file flow (in
  T3 Code, use `request_secret` with private file delivery when available).
  Confirm the file is on the daemon host, user-owned, regular, mode `0600` or
  stricter, and not a symlink. The user may prepare it over SSH or another
  secure channel. Never ask for or receive the password in ordinary chat, or
  put it in SSH command text, shell arguments/history, or logs. The daemon
  leaves the file in place; remind the user to remove it after authorized work.
- If the user chooses phrase access and lists are not set up, tell them to
  press `g` in the daemon terminal. Phrase setup requires GnuPG (`gpg`); the
  user handles it. Password-file access does not require phrase setup.

Phrase arguments may appear in process listings or shell history; never
echo or log them. Let `sudo-request` manage the daemon; do not edit its config
or start or stop it separately. Root
ownership protects the executable, not the config or daemon from a same-UID
agent; use a separate OS account or isolation boundary for untrusted agents.
If no terminal emulator is found, tell the user.
