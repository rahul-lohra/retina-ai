#!/bin/bash
# Finder and the Connect GPU window use the same verified SSH connection.
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-open}" in
    stop|start) exec .venv/bin/python -I -m freefall.jarvis_ssh "$1" ;;
    open)
        .venv/bin/python -I -m freefall.jarvis_ssh start
        open app/build/Freefall.app ;;
    *) echo "Use start, stop, or no argument to connect and open Freefall."; exit 2 ;;
esac
