# sudo-request

A `sudo` alternative with a human in the loop: every privileged command
goes through a **daemon in its own terminal window**, where you approve
or deny it. Single file, standard library only (Python 3).

> AI was used heavily during development, with human review and testing
> of all code. Personal tool, shared in case it's useful to others.

Ideal with an app like OpenCode where commands get run for you: the
agent runs `sudo-request …` instead of `sudo …`, and **you** normally
approve each privileged command in the daemon window. Optional one-time
phrases can refresh the sudo ticket or change runtime approval settings.
See `SKILL.md`.

```sh
sudo-request pacman -Syu
echo foo | sudo-request tee /etc/example.conf
sudo-request -u paru -Syu
```

Requirements: Linux, Python 3, `sudo`, and a terminal emulator. GnuPG
(`gpg`) is required to generate the phrase lists and to use password
phrases. `-s set` still requires a one-time settings phrase, but does not
itself use GPG; ordinary requests and `-s pull` need neither GPG nor a
phrase.

## Download & Install

Releases (Codeberg upstream, GitHub mirror):

- <https://codeberg.org/marvin1099/sudo-request/releases>
- <https://github.com/marvin1099/sudo-request/releases>

Quickstart — install a root-owned executable (recommended for agent use):

```sh
mkdir -p ~/.cache/sudo-request
curl -fSL -o ~/.cache/sudo-request/sudo-request \
  https://codeberg.org/marvin1099/sudo-request/releases/download/v0.3.0/sudo-request
sudo install -o root -g root -m 0755 ~/.cache/sudo-request/sudo-request \
  /usr/local/bin/sudo-request
sudo chown root:root /usr/local/bin/sudo-request
sudo chmod 0755 /usr/local/bin/sudo-request
```

The `install -o/-g/-m` options already set root ownership and mode; the
explicit `chown`/`chmod` lines make those permissions easy to verify or
reapply. Keep `/usr/local/bin` and its parent directories root-owned and
not writable by regular users. A user-local install (for example, under
`~/.local/bin`) is editable by that user and is not hardened against an
agent running under the same account.

To install from source, use the same commands with your local
`sudo-request` file as the `install` source.

## Skill install (for AI agents)

`SKILL.md` teaches an agent to use `sudo-request` instead of `sudo`.
Skill folders differ per agent, so place it yourself — OpenCode shown
as example (replace the folder with your setup's):

```sh
curl -fSL -o ~/Downloads/SKILL.sudo-request.md \
  https://codeberg.org/marvin1099/sudo-request/releases/download/v0.3.0/SKILL.md
mkdir -p ~/.config/opencode/skills/sudo-request
cp ~/Downloads/SKILL.sudo-request.md \
  ~/.config/opencode/skills/sudo-request/SKILL.md
```

## How it works (read this first)

**Who is in control:**

- The **daemon runs as you, in its terminal**, holds the sudo timestamp,
  and executes commands. It starts **automatically** on first use (a
  terminal window pops up) and serves until you close it.
- The **`sudo-request` command is a messenger** over a same-user Unix
  socket. Ordinary requests require approval in the daemon window unless
  `auto_accept` is on. The documented `-s` routes allow phrase-protected
  runtime setting changes or one-time sudo-ticket refreshes.
- The daemon's private control entrypoint stays internal; only the
  documented `-s` operations are exposed to clients.

```
 your shell                  daemon terminal (yours, auto-spawned)
 ──────────                  ─────────────────────────────────────
 sudo-request cmd ──socket─► [sudo] authenticating (if needed)
                             [0001] REQUEST 'pacman' '-Syu'
                             [0001] Allow? [y/N] ──► you press y/n
                             [0001] ACCEPTED, runs via sudo, streams back
```

Sudo timestamps are per-terminal (`tty_tickets`), so the daemon's
terminal is the *only* place that ever holds one — your other shells
stay unauthenticated.

## Usage

Only the first argument is ever read as an option, and only when it
starts with `-`. Everything else is the command, verbatim.

| Option | Meaning                                                        |
| ------ | -------------------------------------------------------------- |
| `-u`   | delegated mode: run as your user with a usable sudo timestamp  |
| `-p`   | pass the remaining arguments to sudo verbatim                    |
| `-s`   | special one-time phrase actions; forms below                    |
| `-h`   | show help (`--help` also works, nothing else long does)        |
| `-v`   | print version                                                  |

Letters combine; `-u` keeps its delegated-mode meaning in a combination
such as `-up`, while standalone `-p` passes all remaining arguments
to sudo rather than interpreting leading dashes as command names. For
example, `sudo-request -p -n true` passes `-n` to sudo, and
`sudo-request -p -- ./-weird-flag` passes a dash-leading command after
sudo's `--`. Ordinary commands still go through the daemon's approval flow.
The exact forms `sudo-request -p -h` and `sudo-request -p --help` display
sudo's help directly. `sudo-request -p -V` displays sudo's version.
Use `-s` on its own; it does not combine with other short options.

### One-time phrase access

To configure access, press **`g` in the spawned daemon terminal**. Enter
your sudo password twice when prompted. The daemon verifies it, then
prints two separate lists of ten 12-word phrases:

- **Settings phrases** each authorize one runtime change to `auto_accept`
  or `keep_sudo`.
- **Password phrases** each unlock the encrypted sudo password once and
  refresh the daemon's sudo ticket; they do not run a command.

Save the lists somewhere private when they are printed; the phrases are
not stored in plaintext or shown again. Pressing `g` again replaces all
remaining phrases (after a `REPLACE` confirmation) and the encrypted
password. It invalidates unused phrases from the previous lists.

```sh
sudo-request -s pull
sudo-request -s set auto_accept on  "<one settings phrase>"
sudo-request -s set keep_sudo off   "<one settings phrase>"
sudo-request -s set auto_accept off --password-file /path/to/private/sudo-password
sudo-request -s passphrase "<one password phrase>"
sudo-request -s password-file /path/to/private/sudo-password
sudo-request pacman -Syu
```

`-s pull` requires no phrase. It reports current settings, remaining phrase
counts, and whether sudo is unlocked. The status check uses `sudo -n -v`,
which may refresh the sudo ticket timeout. Setting changes last only until
changed again or the daemon exits. In particular, `auto_accept on` skips
confirmation for requests already waiting at an approval prompt and those
that arrive later. Turn it off with another settings phrase or an
authenticated password-file setting change when finished.

`-s set SETTING VALUE PHRASE` changes one runtime setting with a one-use
settings phrase. Alternatively, `-s set SETTING VALUE --password-file FILE`
authenticates the user's sudo credential from a private file before changing
the setting. This changes only the daemon's runtime state; it runs no command
and does not edit system or persistent configuration. The password file
follows the same ownership, permission, symlink, and cleanup rules as the
`-s password-file` ticket-refresh form below.

`-s passphrase` consumes a generated one-use password phrase (not the raw
sudo password) and refreshes the daemon's sudo ticket, but executes no
command. The daemon decrypts the sudo password locally and never sends or
logs it. The ticket lasts for sudo's configured
timeout (often five minutes); if `keep_sudo` is on, the daemon refreshes it
while running. A phrase is spent even if authentication or decryption
fails; do not retry it.

Refreshing the ticket does **not** turn on automatic request approval.
Ordinary commands still need the daemon's `y` approval unless `auto_accept`
is on. To work unattended, separately authorize a settings phrase or
password-file setting change to turn on `auto_accept`; while enabled,
ordinary requests—including ones already waiting at an approval prompt—are
automatically approved until it is turned off or the daemon exits. Password
and settings phrases are distinct lists. Phrase arguments can appear briefly
in process listings and shell history; quote them and keep those channels
private.

`-s password-file FILE` is an alternative direct ticket refresh for remote
use when the user explicitly authorizes it. The daemon reads the password
from the file, runs no command, does not approve requests, and does not log
the password or file path.
The file must be a regular file owned by the current user, inaccessible to
group/other users (for example, mode `0600`), and not a symlink; it may
contain one password line up to 4096 bytes. The daemon does not remove it.
Delete the temporary file after use; while it remains, it can be reused.
To allow unattended ordinary requests while away, separately authorize and
run `sudo-request -s set auto_accept on --password-file FILE`. This also
approves requests already waiting at an approval prompt. The setting is
runtime-only; turn it off (and restore `keep_sudo` if changed) before
deleting the password file.

If the daemon restarts with password phrases configured, it can start
without an interactive sudo prompt; `-s passphrase` can authenticate it
while the user is away. Ordinary requests still follow the normal approval
flow unless `auto_accept` is on. GnuPG is needed to generate both phrase
pools and to use password phrases. A `-s set` operation still requires a
one-time settings phrase or sudo-authenticated password file, but does not
use GPG; ordinary requests and `-s pull` need neither GPG nor a phrase. The
direct `-s password-file` alternative also does not use GPG.

## Daemon window keys (no Enter needed)

| Key | Effect                                                        |
| --- | ------------------------------------------------------------- |
| `y` | approve (`n`/Enter denies)                                    |
| `a` | toggle auto-accept on/off                                     |
| `k` | toggle keep-sudo (stay authenticated) on/off                  |
| `s` | show current settings                                         |
| `g` | generate/re-generate settings and password phrase lists       |
| `h` | show the reminder                                             |

`a`, `k`, and `s` also work during an `Allow?` prompt (toggle/show, then
ask again). Press `g` while the daemon is idle, not during a request.
While `sudo` reads a password, key grabbing pauses.

## Config

Lives at `~/.config/sudo-request/config.json` — defaults created on
first run, missing keys filled in, path shown in the daemon window.

| Key                | Default | Meaning                                              |
| ------------------ | ------- | ---------------------------------------------------- |
| `keep_sudo`        | `true`  | keep the sudo timestamp alive                        |
| `auto_accept`      | `false` | skip confirmation prompts                            |
| `keepalive_interval` | `60`  | seconds between timestamp refreshes                  |
| `confirm_timeout`  | `900`   | seconds before an unanswered prompt denies           |
| `terminal`         | `null`  | preferred terminal (`$TERMINAL`, else autodetect)     |
| `audit_log`        | `null`  | JSON-lines audit log path (`null` = off)             |
| `audit_command/env/stdin/exit` | `true` | what gets logged (stdin capped at 64 KiB)   |
| `audit_stdout/stderr` | `false` | log output (1 MiB cap; off to keep the log small) |

The generated phrase metadata and encrypted password are kept in
`~/.config/sudo-request/config.json` (or `$XDG_CONFIG_HOME`). The daemon
creates the directory with mode `0700` and writes the file atomically with
mode `0600`. Password ciphertext is produced by GnuPG using AES-256; the
phrase lists themselves are not persisted in plaintext.

Denied and failed-auth requests are logged too (no exit code).
Successful phrase-authorized `-s set` changes are also written to the
configured audit log, including the setting and new value but never the
phrase itself.
Runtime toggles and `-s set` changes are never written back — restart
restores config values; edit the JSON (or delete it for a fresh first-run
setup) to change them permanently.

Environment passes through **except** known hijack vectors (`LD_*` /
`DYLD_*`, shell-init, locale-path and interpreter-library vars,
shellshock-style exports); `sudo` filters on top of that.

## Testing

Standard library `unittest` only:

```sh
cd sudo-request
python3 -m unittest discover -s tests -v
```

Never touches your real daemon, config, or sudo. Uses
**`tests/fixtures/fake-sudo`**, **`tests/fixtures/fake-gpg`**, and **fake
terminals** (`test_console_pty.py` drives the console through a `pty`
pair). Tests cover one-use phrase consumption, status reads, and the
special password path. Timeouts plus per-test teardown mean failures
report instead of hanging.

| File                    | What it covers                                              |
| ----------------------- | ----------------------------------------------------------- |
| `test_parser.py`        | flags, `-p` passthrough, combos, rejections                 |
| `test_config_env.py`    | config defaults/populate, env blacklist, terminal, first-run |
| `test_console_pty.py`   | instant keys, answers, ESC swallowing, draining             |
| `test_integration.py`   | live daemon+client: stdio, exit codes, audit log, deny paths |

## Agent installation permissions

For a deployed copy that an agent running as your user must not be able
to edit, install the executable in a root-owned system directory:

```sh
sudo install -o root -g root -m 0755 ./sudo-request \
  /usr/local/bin/sudo-request
```

For an existing installation, the equivalent is:

```sh
sudo chown root:root /usr/local/bin/sudo-request
sudo chmod 0755 /usr/local/bin/sudo-request
```

With root ownership, mode `0755` lets users read and execute the program
but only root can change it. Keep parent directories root-owned and not
writable by regular users too. This protects the installed program, not a
user-owned checkout elsewhere on `PATH`.

Do **not** make the user config root-owned or read-only: the user-run
daemon must update it when one-time phrases are consumed or regenerated.
Its `0700` directory and `0600` file permissions protect it from other
unprivileged accounts; root can still read or change them. A process
running as the same user can also change user-owned files regardless of a
read-only mode bit. Root-owning the executable protects its code only; it
does **not** isolate the daemon from an agent running under the same UID.
Such an agent can edit the user config (including `auto_accept`), stop the
daemon, or restart it with altered settings. If the agent is not trusted
with those powers, run it under a separate OS account or another isolation
boundary; root-owned executable permissions alone are not sufficient.
