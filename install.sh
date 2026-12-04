#!/usr/bin/env bash
# Installs revgen onto your PATH as `revgen`.
set -e

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="/usr/local/bin/revgen"

chmod +x "$HERE/revgen.py"

if [ -w /usr/local/bin ] || [ "$EUID" -eq 0 ]; then
    ln -sf "$HERE/revgen.py" "$TARGET"
    echo "[+] linked $TARGET -> $HERE/revgen.py"
else
    sudo ln -sf "$HERE/revgen.py" "$TARGET"
    echo "[+] linked (via sudo) $TARGET -> $HERE/revgen.py"
fi

python3 -c "import yaml" 2>/dev/null || {
    echo "[+] installing missing dependency: pyyaml"
    pip3 install --break-system-packages pyyaml 2>/dev/null || pip3 install --user pyyaml
}

echo "[+] done. Try:  revgen -l"
