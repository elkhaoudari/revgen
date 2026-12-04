#!/usr/bin/env python3
"""
revgen - fast terminal reverse shell generator
Inspired by revshells.com, PayloadsAllTheThings and pentestmonkey's cheat sheet.

    revgen -t py -i 10.10.10.5 -p 4444
    revgen -php -i 10.10.10.5 -p 4444 -o shell.php
    revgen -nc -i 10.10.10.5 -p 4444 -e b64
    revgen -l
    revgen -l windows
    revgen            # interactive picker
"""

import argparse
import base64
import os
import shlex
import subprocess
import sys
import urllib.parse

try:
    import yaml
except ImportError:
    sys.exit("[!] PyYAML is required: pip install --break-system-packages pyyaml")

HERE = os.path.dirname(os.path.realpath(__file__))
PAYLOAD_FILE = os.path.join(HERE, "payloads.yaml")

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"


def color(s, c):
    if not sys.stdout.isatty():
        return s
    return f"{c}{s}{RESET}"


def load_payloads():
    if not os.path.exists(PAYLOAD_FILE):
        sys.exit(f"[!] payload file not found: {PAYLOAD_FILE}")
    with open(PAYLOAD_FILE, "r") as f:
        data = yaml.safe_load(f)
    by_id = {}
    by_shortcut = {}
    for entry in data:
        by_id[entry["id"]] = entry
        by_shortcut[entry["shortcut"]] = entry
    return data, by_id, by_shortcut


CATEGORY_LABELS = {
    "unix": "Unix / Linux one-liners",
    "windows": "Windows",
    "webshell": "Web shells (no ip/port — drop on target, hit with ?cmd=)",
    "stager": "Stagers / download-and-execute",
}
CATEGORY_COLOR = {
    "unix": GREEN,
    "windows": BLUE,
    "webshell": MAGENTA,
    "stager": YELLOW,
}


def list_payloads(payloads, category_filter=None, search=None):
    grouped = {}
    for p in payloads:
        if category_filter and p["category"] != category_filter:
            continue
        if search:
            hay = f"{p['id']} {p['shortcut']} {p['desc']}".lower()
            if search.lower() not in hay:
                continue
        grouped.setdefault(p["category"], []).append(p)

    if not any(grouped.values()):
        print("[!] no matching payloads")
        return

    for cat in ("unix", "windows", "webshell", "stager"):
        entries = grouped.get(cat)
        if not entries:
            continue
        c = CATEGORY_COLOR.get(cat, RESET)
        print(color(f"\n== {CATEGORY_LABELS.get(cat, cat)} ==", BOLD + c))
        for p in entries:
            flag = color(f"-{p['shortcut']}", c)
            tid = color(p["id"], DIM)
            print(f"  {flag:<16} {tid:<20} {p['desc']}")
    print()
    print(color("Use:", BOLD) + "  revgen -t <id>  OR  revgen -<shortcut>  -i <ip> -p <port>")


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------

def encode_payload(payload, mode, category):
    """Return (final_text, note) where note is an optional usage hint."""
    if mode in (None, "raw"):
        return payload, None

    if mode == "b64":
        b = base64.b64encode(payload.encode()).decode()
        return b, "Decode with: echo <b64> | base64 -d | bash"

    if mode == "b64exec":
        b = base64.b64encode(payload.encode()).decode()
        wrapped = f"echo {b} | base64 -d | bash"
        return wrapped, None

    if mode == "url":
        return urllib.parse.quote(payload), None

    if mode == "hex":
        return payload.encode().hex(), "Decode with: echo <hex> | xxd -r -p | bash"

    if mode == "psenc":
        if category != "windows":
            print(color("[!] --encode psenc is meant for powershell payloads; encoding anyway", YELLOW))
        # real -EncodedCommand format: UTF-16LE then base64
        utf16 = payload.encode("utf-16-le")
        b = base64.b64encode(utf16).decode()
        return f"powershell -nop -w hidden -enc {b}", None

    raise ValueError(f"unknown encoding: {mode}")


# ---------------------------------------------------------------------------
# Listener helper
# ---------------------------------------------------------------------------

def listener_command(entry, port):
    tid = entry["id"]
    if tid.startswith("socat"):
        return f"socat file:`tty`,raw,echo=0 tcp-listen:{port}"
    if tid == "ncat-ssl":
        return f"ncat -lvnp {port} --ssl"
    if tid in ("powershell-stager",):
        return f"python3 -m http.server {port}   # serve shell.ps1 from this directory"
    if entry["category"] == "webshell":
        return None
    return f"nc -lvnp {port}"


# ---------------------------------------------------------------------------
# Clipboard
# ---------------------------------------------------------------------------

def copy_to_clipboard(text):
    candidates = [
        ["pbcopy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
        ["clip.exe"],
        ["wl-copy"],
    ]
    for cmd in candidates:
        try:
            p = subprocess.run(cmd, input=text.encode(), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
            if p.returncode == 0:
                return cmd[0]
        except FileNotFoundError:
            continue
    return None


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render(entry, ip, port, shell):
    text = entry["template"].strip("\n")
    text = text.replace("%%IP%%", ip or "")
    text = text.replace("%%PORT%%", str(port) if port is not None else "")
    text = text.replace("%%SHELL%%", shell)
    return text


def emit(entry, text, args):
    note = None
    final, note = encode_payload(text, args.encode, entry["category"])

    if args.output:
        with open(args.output, "w") as f:
            f.write(final + ("\n" if not final.endswith("\n") else ""))
        if not args.raw_only:
            print(color(f"[+] {entry['id']} ({entry['category']}) -> {args.output}", GREEN + BOLD))
        if args.chmod_x:
            os.chmod(args.output, 0o755)
            if not args.raw_only:
                print(color(f"[+] chmod +x {args.output}", DIM))
    else:
        if args.raw_only:
            print(final)
        else:
            print(color(f"[+] {entry['id']}", GREEN + BOLD) + color(f"  ({entry['desc']})", DIM))
            print(final)

    if note and not args.raw_only:
        print(color(f"    note: {note}", YELLOW))

    if args.listener and not args.raw_only:
        lc = listener_command(entry, args.port)
        if lc:
            print(color(f"    listener: {lc}", CYAN))

    if args.copy:
        used = copy_to_clipboard(final)
        if used and not args.raw_only:
            print(color(f"    copied to clipboard ({used})", CYAN))
        elif not used and not args.raw_only:
            print(color("    [!] no clipboard tool found (tried pbcopy/xclip/xsel/clip.exe/wl-copy)", RED))


# ---------------------------------------------------------------------------
# Interactive picker (no fzf dependency, plain numbered menu, uses fzf if present)
# ---------------------------------------------------------------------------

def interactive_pick(payloads):
    try:
        subprocess.run(["fzf", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        has_fzf = True
    except FileNotFoundError:
        has_fzf = False

    if has_fzf:
        lines = [f"{p['id']}\t[{p['category']}]\t{p['desc']}" for p in payloads]
        try:
            proc = subprocess.run(["fzf", "--delimiter", "\t", "--with-nth", "1,2,3",
                                    "--prompt", "revgen> "],
                                   input="\n".join(lines).encode(), stdout=subprocess.PIPE)
            chosen = proc.stdout.decode().strip()
            if not chosen:
                sys.exit(0)
            chosen_id = chosen.split("\t")[0]
            for p in payloads:
                if p["id"] == chosen_id:
                    return p
        except Exception:
            pass  # fall through to manual menu

    print(color("revgen - interactive mode\n", BOLD))
    for i, p in enumerate(payloads, 1):
        c = CATEGORY_COLOR.get(p["category"], RESET)
        print(f"  {color(str(i).rjust(2), DIM)}) {color(p['id'], c):<22} {p['desc']}")
    while True:
        choice = input(color("\n#? ", BOLD)).strip()
        if not choice:
            continue
        if choice.isdigit() and 1 <= int(choice) <= len(payloads):
            return payloads[int(choice) - 1]
        for p in payloads:
            if p["id"] == choice or p["shortcut"] == choice:
                return p
        print(color("invalid choice", RED))


def build_arg_parser(payloads):
    parser = argparse.ArgumentParser(
        prog="revgen",
        description="Fast terminal reverse shell generator (bash/nc/python/php/powershell/...)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("-i", "--ip", help="attacker/listener IP")
    parser.add_argument("-p", "--port", type=int, help="listener port")
    parser.add_argument("-t", "--type", help="payload id (see -l)")
    parser.add_argument("-l", "--list", nargs="?", const="__all__", metavar="CATEGORY",
                         help="list available payloads, optionally filtered by category "
                              "(unix/windows/webshell/stager)")
    parser.add_argument("--search", help="filter -l output by keyword")
    parser.add_argument("-e", "--encode", choices=["raw", "b64", "b64exec", "url", "hex", "psenc"],
                         default="raw", help="encode the final payload (default: raw)")
    parser.add_argument("-s", "--shell", default="/bin/sh",
                         help="shell to spawn for templates that need one (default: /bin/sh)")
    parser.add_argument("-o", "--output", help="write payload to file instead of stdout")
    parser.add_argument("-c", "--copy", action="store_true", help="copy result to clipboard")
    parser.add_argument("--listener", action="store_true",
                         help="also print the matching listener command")
    parser.add_argument("-x", "--chmod-x", action="store_true",
                         help="chmod +x the output file")
    parser.add_argument("-a", "--all", action="store_true",
                         help="generate every unix+windows payload for the given ip/port into ./out/")
    parser.add_argument("-r", "--raw-only", action="store_true",
                         help="print only the raw payload, no banners/notes (for piping)")

    # dynamic single-dash shortcuts, e.g. -php -py -nc -ps -socat ...
    seen = set()
    for p in payloads:
        sc = p["shortcut"]
        if sc in seen:
            continue
        seen.add(sc)
        parser.add_argument(f"-{sc}", dest="type_shortcut", action="store_const",
                             const=p["id"], help=argparse.SUPPRESS)

    return parser


def main():
    payloads, by_id, by_shortcut = load_payloads()
    parser = build_arg_parser(payloads)
    args = parser.parse_args()

    if args.list is not None:
        cat = None if args.list == "__all__" else args.list
        list_payloads(payloads, category_filter=cat, search=args.search)
        return

    # resolve chosen type: -t wins, else a -<shortcut> flag, else interactive
    chosen_id = args.type or getattr(args, "type_shortcut", None)

    if args.all:
        if not args.ip or not args.port:
            sys.exit("[!] --all requires -i/--ip and -p/--port")
        outdir = args.output or "out"
        os.makedirs(outdir, exist_ok=True)
        count = 0
        for p in payloads:
            if p["category"] not in ("unix", "windows"):
                continue
            text = render(p, args.ip, args.port, args.shell)
            final, _ = encode_payload(text, args.encode, p["category"])
            fname = os.path.join(outdir, f"{p['id']}.{p['ext']}")
            with open(fname, "w") as f:
                f.write(final + "\n")
            count += 1
        print(color(f"[+] wrote {count} payloads to {outdir}/", GREEN + BOLD))
        return

    if not chosen_id:
        if sys.stdin.isatty():
            entry = interactive_pick(payloads)
            chosen_id = entry["id"]
        else:
            parser.print_help()
            sys.exit(1)

    entry = by_id.get(chosen_id) or by_shortcut.get(chosen_id)
    if not entry:
        sys.exit(f"[!] unknown payload type: {chosen_id!r} (use -l to list)")

    if not entry.get("no_ip_port"):
        if not args.ip:
            args.ip = input(color("IP   > ", BOLD)).strip() if sys.stdin.isatty() else None
        if not args.port:
            port_raw = input(color("Port > ", BOLD)).strip() if sys.stdin.isatty() else None
            args.port = int(port_raw) if port_raw else None
        if not args.ip or not args.port:
            sys.exit("[!] this payload needs -i/--ip and -p/--port")

    text = render(entry, args.ip, args.port, args.shell)
    emit(entry, text, args)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        sys.exit(130)
