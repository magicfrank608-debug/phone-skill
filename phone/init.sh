#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export PHONE_RUNTIME="${PHONE_RUNTIME:-${CODEX_HOME:-$HOME/.codex}/phone-mcp-runtime}"
venv="$PHONE_RUNTIME/env/bin/python"
for py in "$venv" python3 python; do
    if "$py" -I -c 'import sys,ensurepip,venv; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
        exec "$py" -B -X utf8 "$here/scripts/init.py" "$@"
    fi
done
if [ -e "$PHONE_RUNTIME/env" ]; then echo "Existing env is unusable. Choose an empty PHONE_RUNTIME." >&2; exit 1; fi
case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) target=x86_64-unknown-linux-gnu; sha=5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9 ;;
    Linux-aarch64) target=aarch64-unknown-linux-gnu; sha=8c02faed8eca1fba99194a9ee56c4795ff78d894bb28559cc2898257d7a88fef ;;
    Darwin-x86_64) target=x86_64-apple-darwin; sha=07fdb9ee2c47f75a690aa112499a47795d16f4d4c6003e1fb039d129a7f75f45 ;;
    Darwin-arm64) target=aarch64-apple-darwin; sha=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1 ;;
    *) echo "Install Python 3.10+ for this platform." >&2; exit 1 ;;
esac
mkdir -p "$PHONE_RUNTIME"
tmp=$(mktemp -d "$PHONE_RUNTIME/uv.XXXXXXXX")
curl --proto '=https' --proto-redir '=https' -fsSL "https://github.com/astral-sh/uv/releases/download/0.14.0/uv-$target.tar.gz" -o "$tmp/uv.tar.gz"
if command -v sha256sum >/dev/null; then sum=$(sha256sum "$tmp/uv.tar.gz"); else sum=$(shasum -a 256 "$tmp/uv.tar.gz"); fi
[ "${sum%% *}" = "$sha" ] || { echo "uv SHA-256 mismatch" >&2; exit 1; }
tar -xzf "$tmp/uv.tar.gz" -C "$tmp" "uv-$target/uv"
export UV_CACHE_DIR="$PHONE_RUNTIME/uv-cache" UV_PYTHON_INSTALL_DIR="$PHONE_RUNTIME/python"
"$tmp/uv-$target/uv" venv --no-config --managed-python --python 3.12 --seed "$PHONE_RUNTIME/env"
exec "$venv" -B -X utf8 "$here/scripts/init.py" "$@"
