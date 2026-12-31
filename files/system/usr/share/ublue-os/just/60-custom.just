# vim: set ft=make :

# Enable Dell Precision 5490 hardware fixes (I2C touchpad udev rule + libinput quirk, IPU6 camera tuning, Mesa EGL & VA-API relay)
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

    echo "Installing Precision 5490 I2C touchpad udev rule & libinput palm-bit quirk..."
    sudo install -Dm644 \
      /usr/share/bluebuild/precision-5490/90-i2c-touchpad.rules \
      /etc/udev/rules.d/90-i2c-touchpad.rules
    sudo install -Dm644 \
      /usr/share/bluebuild/precision-5490/local-overrides.quirks \
      /etc/libinput/local-overrides.quirks
    sudo udevadm control --reload-rules
    sudo udevadm trigger

    echo "Installing libcamera OV01A10 tuning config & WirePlumber Mesa EGL override..."
    sudo install -Dm644 \
      /usr/share/bluebuild/precision-5490/libcamera/configuration.yaml \
      /etc/libcamera/configuration.yaml
    install -Dm644 \
      /usr/share/bluebuild/precision-5490/50-libcamera-egl.conf \
      "$HOME/.config/systemd/user/wireplumber.service.d/50-libcamera-egl.conf"

    echo "Restarting WirePlumber and enabling user IPU6 -> v4l2loopback webcam relay..."
    systemctl --user daemon-reload
    systemctl --user restart wireplumber.service
    systemctl --user enable --now ipu6-v4l2-relay.service
    echo "Done. Check status with: systemctl --user status wireplumber.service ipu6-v4l2-relay.service"

# Disable and remove Dell Precision 5490 hardware fixes
[group('Custom')]
remove-precision-5490:
    #!/usr/bin/env bash
    set -euo pipefail
    systemctl --user disable --now ipu6-v4l2-relay.service 2>/dev/null || true
    rm -f "$HOME/.config/systemd/user/wireplumber.service.d/50-libcamera-egl.conf"
    rmdir --ignore-fail-on-non-empty "$HOME/.config/systemd/user/wireplumber.service.d" 2>/dev/null || true
    sudo rm -f /etc/libcamera/configuration.yaml /etc/udev/rules.d/90-i2c-touchpad.rules /etc/libinput/local-overrides.quirks
    sudo rmdir --ignore-fail-on-non-empty /etc/libinput 2>/dev/null || true
    sudo udevadm control --reload-rules
    systemctl --user daemon-reload
    systemctl --user restart wireplumber.service 2>/dev/null || true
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
