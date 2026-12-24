#!/bin/bash
set -e

# stop and remove systemd service
sudo systemctl stop afg.service 2>/dev/null || true
sudo systemctl disable afg.service 2>/dev/null || true
sudo rm -f /lib/systemd/system/afg.service
sudo systemctl daemon-reload

# remove udev rule
sudo rm -f /etc/udev/rules.d/99-afg-controller.rules
sudo udevadm control --reload-rules
sudo udevadm trigger

echo "afg.service and 99-afg-controller.rules have been removed."
