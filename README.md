# revgen

A fast, offline, terminal-only reverse shell generator. Same idea as
[revshells.com](https://revshells.com), but no browser, no dropdown
clicking — one command gives you the payload, optionally encoded,
optionally saved straight to a file, with the matching listener
command alongside it.

29 payload types out of the box: Unix one-liners (bash, nc in three
flavors, ncat, socat, python2/3, perl x2, ruby, php x3, awk, go, lua,
java, telnet, node), Windows (PowerShell TCP + `-EncodedCommand`,
PowerShell stager, nc.exe, Python→cmd.exe, PHP→nc.exe), and four
drop-in web shells (PHP, JSP, ASPX).

## Install

```bash
./install.sh
```

This symlinks `revgen.py` to `/usr/local/bin/revgen` and makes sure
`pyyaml` is installed. Or just run it in place:

```bash
python3 revgen.py -l
```

## Usage

```bash
# list everything, grouped by category
revgen -l
revgen -l windows
revgen -l --search php

# generate with the full flag
revgen -t python3 -i 10.10.10.5 -p 4444

# or with a shortcut flag — same thing, faster to type
revgen -py -i 10.10.10.5 -p 4444

# write straight to a file
revgen -php -i 10.10.10.5 -p 4444 -o shell.php

# base64 it (also: url, hex, b64exec, psenc)
revgen -nc -i 10.10.10.5 -p 4444 -e b64

# proper powershell -EncodedCommand (UTF-16LE + base64, ready to paste)
revgen -ps -i 10.10.10.5 -p 4444 -e psenc

# print the listener command next to the payload
revgen -socat -i 10.10.10.5 -p 4444 --listener

# copy straight to clipboard instead of / as well as printing
revgen -nc -i 10.10.10.5 -p 4444 -c

# generate every unix+windows payload at once into ./out/
revgen --all -i 10.10.10.5 -p 4444

# no args = interactive picker (uses fzf if you have it installed)
revgen
```

### Flags

| Flag | Meaning |
|---|---|
| `-t / --type <id>` | payload id, e.g. `python3`, `php-exec`, `powershell-tcp` |
| `-<shortcut>` | shorthand for `-t`, e.g. `-py`, `-php`, `-nc`, `-ps`, `-socat` |
| `-i / --ip` | attacker IP |
| `-p / --port` | listener port |
| `-e / --encode` | `raw` (default) · `b64` · `b64exec` (self-decoding one-liner) · `url` · `hex` · `psenc` (real PowerShell `-EncodedCommand`) |
| `-s / --shell` | shell to spawn, default `/bin/sh` (try `/bin/bash`, `/bin/zsh`...) |
| `-o / --output` | write to a file instead of stdout |
| `-x / --chmod-x` | chmod +x the output file |
| `-c / --copy` | copy the final payload to the clipboard |
| `--listener` | also print the matching `nc`/`socat`/`ncat` listener command |
| `-a / --all` | dump every unix+windows payload for the given ip/port into `./out/` (or `-o DIR`) |
| `-r / --raw-only` | print nothing but the raw payload — for piping into other tools |
| `-l / --list [category]` | list payloads, optionally filtered to `unix` / `windows` / `webshell` / `stager`, combine with `--search` |

Web shells (`php-webshell`, `jsp-webshell`, `aspx-webshell`, ...) don't
need `-i`/`-p` — they take the command as a request parameter
(`?cmd=`) once dropped on the target.

## Adding more payloads

Everything lives in `payloads.yaml` — no code changes needed. Each
entry:

```yaml
- id: my-shell
  category: unix        # unix | windows | webshell | stager
  shortcut: my
  desc: One-line description shown in -l
  ext: sh                # file extension used by -o / --all
  needs_shell: true       # set if template uses %%SHELL%%
  template: |
    your payload here with %%IP%% %%PORT%% %%SHELL%% tokens
```

Add a line to `payloads.yaml` and it's immediately available as
`revgen -t my-shell` / `revgen -my`.

## Credit

Payloads adapted from [revshells.com](https://revshells.com) (sec-js /
Chris Wild et al.), [PayloadsAllTheThings' Reverse Shell
Cheatsheet](https://github.com/swisskyrepo/PayloadsAllTheThings),
[pentestmonkey's reverse shell
cheat sheet](http://pentestmonkey.net/cheat-sheet/shells/reverse-shell-cheat-sheet),
and [Nishang](https://github.com/samratashok/nishang)
(`Invoke-PowerShellTcp`) for the PowerShell shell.

## Legal

For authorized testing (CTFs, labs, engagements you're scoped for)
only. You're responsible for how you use this.
