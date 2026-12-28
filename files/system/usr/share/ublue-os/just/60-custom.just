# vim: set ft=make :

# Enable Dell Precision 5490 hardware fixes (I2C touchpad udev rule + IPU6 Webex webcam relay)
[group('Custom')]
setup-precision-5490:
    #!/usr/bin/env bash
    set -euo pipefail

    PRODUCT="$(cat /sys/class/dmi/id/product_name 2>/dev/null || echo unknown)"
    if [[ "$PRODUCT" != "Precision 5490" ]]; then
      echo "Detected hardware: ${PRODUCT} (expected: Precision 5490)"
      read -r -p "Continue anyway? [y/N] " reply
      [[ "$reply" =~ ^[Yy]$ ]] || exit 0
    fi

    echo "Installing Precision 5490 I2C touchpad udev rule..."
    sudo install -Dm644 \
      /usr/share/bluebuild/precision-5490/90-i2c-touchpad.rules \
      /etc/udev/rules.d/90-i2c-touchpad.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger

    echo "Enabling user IPU6 -> v4l2loopback webcam relay..."
    systemctl --user daemon-reload
    systemctl --user enable --now ipu6-v4l2-relay.service
    echo "Done. Check status with: systemctl --user status ipu6-v4l2-relay.service"

# Disable and remove Dell Precision 5490 hardware fixes
[group('Custom')]
remove-precision-5490:
    #!/usr/bin/env bash
    set -euo pipefail
    systemctl --user disable --now ipu6-v4l2-relay.service 2>/dev/null || true
    sudo rm -f /etc/udev/rules.d/90-i2c-touchpad.rules
    sudo udevadm control --reload-rules
    echo "Removed Precision 5490 hardware fixes."

# Remove unwanted preinstalled Aurora Flatpaks (Thunderbird, Kontact, Fcitx5)
[group('Custom')]
clean-flatpaks:
    #!/usr/bin/env bash
    set -euo pipefail
    flatpak uninstall -y \
      org.mozilla.thunderbird \
      org.kde.kontact \
      org.fcitx.Fcitx5 \
      org.fcitx.Fcitx5.Addon.Chewing \
      org.fcitx.Fcitx5.Addon.ChineseAddons \
      org.fcitx.Fcitx5.Addon.Hangul \
      org.fcitx.Fcitx5.Addon.Mozc \
      org.fcitx.Fcitx5.Addon.Unikey 2>/dev/null || true
