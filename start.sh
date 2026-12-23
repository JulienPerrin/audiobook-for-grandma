#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

mkdir -p log

# shellcheck source=/dev/null
source .venv/bin/activate

./read-8BitDo-usb-input.sh >> log/8BitDo.log
echo "App has been launched"
