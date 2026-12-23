#!/bin/bash
set -e

sudo apt update
sudo apt install -y python3 espeak espeak-ng alsa-utils ffmpeg libespeak1 joystick curl

# install the voice that you like
# add MBrola voice to espeak
sudo apt install -y mbrola mbrola-fr1 mbrola-fr4

# install uv if not already installed
if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

# install python dependencies & package in .venv
uv sync --no-dev

# launch audiobook-for-grandma at startup
sudo cp afg.service /lib/systemd/system/afg.service
sudo chmod 644 /lib/systemd/system/afg.service
sudo systemctl daemon-reload
sudo systemctl enable afg.service
sudo systemctl start afg.service
