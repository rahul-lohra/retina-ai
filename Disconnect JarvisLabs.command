#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
exec "./Connect JarvisLabs.command" stop
