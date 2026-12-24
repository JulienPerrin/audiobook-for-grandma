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

# generate audio feedback sounds (.wav) for instant playback with aplay
mkdir -p sounds
ffmpeg -y -loglevel quiet -f lavfi -i "sine=f=440:d=0.08" -f lavfi -i "sine=f=659:d=0.10" \
    -filter_complex "[0:a]afade=t=in:d=0.01,afade=t=out:st=0.07:d=0.01[a];[1:a]afade=t=in:d=0.01,afade=t=out:st=0.09:d=0.01[b];[a][b]concat=n=2:v=0:a=1,volume=0.3" \
    sounds/start.wav
ffmpeg -y -loglevel quiet -f lavfi -i "sine=f=659:d=0.08" -f lavfi -i "sine=f=440:d=0.10" \
    -filter_complex "[0:a]afade=t=in:d=0.01,afade=t=out:st=0.07:d=0.01[a];[1:a]afade=t=in:d=0.01,afade=t=out:st=0.09:d=0.01[b];[a][b]concat=n=2:v=0:a=1,volume=0.3" \
    sounds/stop.wav
ffmpeg -y -loglevel quiet -f lavfi -i "sine=frequency=523:duration=0.08" \
    -af "afade=t=in:d=0.012,afade=t=out:st=0.068:d=0.012,volume=0.3" \
    sounds/up.wav
ffmpeg -y -loglevel quiet -f lavfi -i "sine=frequency=392:duration=0.08" \
    -af "afade=t=in:d=0.012,afade=t=out:st=0.068:d=0.012,volume=0.3" \
    sounds/down.wav
ffmpeg -y -loglevel quiet -f lavfi -i "sine=f=523:d=0.07" -f lavfi -i "anullsrc=d=0.05" -f lavfi -i "sine=f=523:d=0.07" \
    -filter_complex "[0:a]afade=t=in:d=0.01,afade=t=out:st=0.06:d=0.01[a];[2:a]afade=t=in:d=0.01,afade=t=out:st=0.06:d=0.01[b];[a][1:a][b]concat=n=3:v=0:a=1,volume=0.3" \
    sounds/skip.wav

# install udev rule for a stable /dev/input/afg-controller symlink (works with any gamepad)
sudo cp 99-afg-controller.rules /etc/udev/rules.d/99-afg-controller.rules
sudo chmod 644 /etc/udev/rules.d/99-afg-controller.rules
sudo udevadm control --reload-rules
sudo udevadm trigger

# launch audiobook-for-grandma at startup
sudo cp afg.service /lib/systemd/system/afg.service
sudo chmod 644 /lib/systemd/system/afg.service
sudo systemctl daemon-reload
sudo systemctl enable afg.service
sudo systemctl start afg.service
