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
sudo-request -p -weird-flag         # -p: pass dash-leading commands verbatim
```

Only the first argument is parsed as options; use `-s` by itself. Other
arguments go to the command (`sudo-request cmd -u` passes `-u` to `cmd`).

## Phrase access — strict gate

Use any `-s` operation only when the user explicitly says they cannot
reach their device (for example, while travelling) but still wants
privileged work done. Do not use it for convenience or routine status
checks. Phrase lists must be preconfigured; the user supplies each phrase.
Each phrase works once, even if the operation fails. The user enters their
sudo password only in the daemon terminal and generates their own phrases.

- `sudo-request -s pull` reads settings and remaining phrase counts; it
  needs no phrase, but is still covered by the gate. It also checks live
  sudo status via `sudo -n -v`, which may refresh the ticket timeout.
- `sudo-request -s set SETTING VALUE PHRASE` changes one runtime setting
  (`SETTING`: `auto_accept` or `keep_sudo`; `VALUE`: `on` or `off`) and
  needs a settings phrase. `auto_accept on` approves all ordinary requests
  until switched off or daemon exit; use it only with explicit authorization.
- `sudo-request -s set SETTING VALUE --password-file FILE` is an alternative
  that authenticates the user's sudo credential before changing the runtime
  setting. It runs no command and does not change persistent/system settings.
  Use only a path the user explicitly provides, or a file created through a
  harness-provided secure password-capture-to-file workflow. The user may
  prepare the file on the daemon host over SSH or another secure channel;
  never put the password in chat, SSH command text, shell arguments/history,
  or logs.
- `sudo-request -s passphrase PHRASE` refreshes sudo's ticket; it runs no
  command and approves no requests. The ticket lasts for sudo's timeout
  unless `keep_sudo` is on. Unattended requests also need separate
  authorization to turn on `auto_accept`.
- `sudo-request -s password-file FILE` refreshes the ticket from a private
  password file, runs no command, and leaves the file in place. Use only a
  path the user explicitly provides; the file must be user-owned, regular,
  mode `0600` or stricter, and not a symlink. The same file requirements
  apply to password-file settings changes. Remind the user to delete it
  after use; the daemon does not remove it.
- If phrases are not set up, tell the user to press `g` in the daemon
  terminal. Setup requires GnuPG (`gpg`); the user handles it.

Phrase arguments may appear in process listings or shell history; never
echo or log them. Let `sudo-request` manage the daemon; do not edit its config
or start or stop it separately. Root
ownership protects the executable, not the config or daemon from a same-UID
agent; use a separate OS account or isolation boundary for untrusted agents.
If no terminal emulator is found, tell the user.
