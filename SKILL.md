---
name: sudo-request
description: Run privileged commands via sudo-request instead of sudo; use one-time phrase actions only when the human explicitly authorizes them.
---

# sudo-request

Use `sudo-request` (not `sudo`) for privileged commands where it is
installed. Normally, the **human approves each command** in a separate
auto-spawned terminal window.

```sh
sudo-request COMMAND [ARGS...]
sudo-request -u COMMAND [ARGS...]   # run as user, sudo is unlocked inside ("paru" needs this as example)
sudo-request -p -weird-flag         # -p: pass dash-leading commands verbatim
sudo-request -s pull                # read current settings; no phrase needed
sudo-request -s set auto_accept off "<settings phrase>"
sudo-request -s passphrase "<password phrase>"  # refresh ticket; runs no command
```

Rules: only the **first** argument is an option and only if it starts
with `-` (short flags, combinable: `-u -p -h -v`; use `-s` by itself).
Everything else is the command verbatim — `sudo-request cmd -u` passes
`-u` to `cmd`. Stdin piping works.

Behavior: commands may **wait on human approval** — be patient, never
retry-loop, never try to answer or automate the prompt. Denial exits
non-zero with `request denied by user`: report it and stop. Exit
codes and stdio pass through transparently.

Special phrase rules:

- Use `-s pull` only to read current runtime settings and remaining phrase
  counts; it does not need a phrase.
- A `-s set` request changes only `auto_accept` or `keep_sudo`, and needs a
  settings phrase explicitly supplied by the human. Each phrase is one-use.
- A `-s passphrase` request consumes one password phrase to refresh the
  daemon's sudo ticket; it runs no command and does not approve requests.
  The ticket lasts for sudo's configured timeout unless `keep_sudo` is on.
  Use it only when the human explicitly gives you a password phrase.
- Normal commands still require human approval unless `auto_accept` is on.
  Turning that setting on requires a separate settings phrase and
  automatically approves subsequent requests until switched off or the
  daemon exits. Never ask for or handle the sudo password itself, and
  never retry a spent or rejected phrase.
- If phrases have not been configured, tell the human to press `g` in the
  daemon terminal and follow its setup prompts. Do not configure the daemon
  or generate phrase lists yourself.
- Phrase arguments are secrets and can appear in process listings or shell
  history. Do not echo, log, reuse, or include them in unrelated commands.

Never otherwise drive, configure, or kill the daemon, and use no
password-pipe tricks around it. The only allowed special actions are the
documented `-s pull` and explicitly human-authorized `-s set` /
`-s passphrase` forms above. On `no terminal emulator found`, tell the human.
