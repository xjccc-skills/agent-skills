#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:/Applications/Codex.app/Contents/Resources:$HOME/.local/bin"
for python in python3.12 python3.13 python3.14 python3.11 python3
do
    if command -v "$python" >/dev/null 2>&1
    then
        exec "$python" -I -B launch.py @ACTION@ "$@"
    fi
done
echo "需要 Python 3.11 或更新版本，推荐 Python 3.12。" >&2
exit 1
