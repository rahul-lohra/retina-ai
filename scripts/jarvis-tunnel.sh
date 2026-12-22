#!/bin/sh
# Use the arguments following "ssh" in the instance's SSH command.
set -eu
if [ "$#" -eq 0 ] || [ "$1" = "--help" ]; then
    echo "Usage: scripts/jarvis-tunnel.sh [-p SSH_PORT] USER@HOST"
    echo "For Ollama, set GPU_PORT=11434. The default GPU port is 8000."
    exit 0
fi
remote_port=${GPU_PORT:-8000}
case "$remote_port" in
    ''|*[!0-9]*) echo "GPU_PORT must be a TCP port" >&2; exit 2 ;;
esac
if ! [ "$remote_port" -ge 1 ] || ! [ "$remote_port" -le 65535 ]; then
    echo "GPU_PORT must be between 1 and 65535" >&2
    exit 2
fi
echo "Forwarding http://127.0.0.1:18000/v1 to the GPU on port $remote_port. Keep this terminal open. Control-C stops the tunnel."
exec /usr/bin/ssh -NT -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
    -L "127.0.0.1:18000:127.0.0.1:$remote_port" "$@"
