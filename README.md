# Custom BlueBuild (Aurora DX) &nbsp; [![bluebuild build badge](https://github.com/avsmithy/blue-build/actions/workflows/build.yml/badge.svg)](https://github.com/avsmithy/blue-build/actions/workflows/build.yml)

Personal custom [BlueBuild](https://blue-build.org/) OS images based on Universal Blue's **Aurora DX** (`stable`), built nightly via GitHub Actions and published to GHCR.

## Image Variants

| Variant | Base Image | Published Image |
| --- | --- | --- |
| `aurora-dx` | `ghcr.io/ublue-os/aurora-dx:stable` | `ghcr.io/avsmithy/aurora-dx:latest` |
| `aurora-dx-nvidia` | `ghcr.io/ublue-os/aurora-dx-nvidia-open:stable` | `ghcr.io/avsmithy/aurora-dx-nvidia:latest` |

## What's Customized

Shared configuration lives in [`recipes/common.yml`](recipes/common.yml):

* **Native packages:** `ghostty` (via `scottames/ghostty` COPR), `1password` + `op` CLI (via BlueBuild `bling`), `chezmoi` (`/usr/bin/chezmoi`), Cisco `Webex` RPM, and Citrix host library deps (`webkit2gtk4.1`, `heimdal-libs`)
* **Laptop (`aurora-dx-nvidia`) hardware fixes:** Dell Precision 5490 I2C touchpad udev rule + on-demand PipeWire/IPU6 → `v4l2loopback` webcam relay (`ipu6-v4l2-relay.service`)
* **Default Flatpaks:** Curated Flathub app set + NVIDIA GeForce NOW (`user` remote)
* **Trimmed defaults:** Strips Thunderbird, Kontact, and Fcitx5 from Aurora's default `system-flatpaks.Brewfile` for fresh installs
* **Already in Aurora DX:** Tailscale CLI, Homebrew (with automatic upgrade timers), Distrobox, Podman/Docker, VS Code

---

## 1. Rebase an Existing Machine

Replace `<variant>` with `aurora-dx` (Intel/AMD) or `aurora-dx-nvidia` (Nvidia).

1. Rebase to the unsigned image first (installs the repo's signing key and policy):
   ```bash
   sudo bootc switch ghcr.io/avsmithy/<variant>:latest
   systemctl reboot
   ```
2. After rebooting, switch to enforce container signature verification:
   ```bash
   sudo bootc switch --enforce-container-sigpolicy ghcr.io/avsmithy/<variant>:latest
   systemctl reboot
   ```
3. *(Optional, one-time on existing installs)* Remove preinstalled Thunderbird/Kontact/Fcitx5 Flatpaks:
   ```bash
   flatpak uninstall -y org.mozilla.thunderbird org.kde.kontact \
     org.fcitx.Fcitx5 org.fcitx.Fcitx5.Addon.Chewing org.fcitx.Fcitx5.Addon.ChineseAddons \
     org.fcitx.Fcitx5.Addon.Hangul org.fcitx.Fcitx5.Addon.Mozc org.fcitx.Fcitx5.Addon.Unikey 2>/dev/null || true
   ```

---

## 2. New Machine Setup (Secrets, Dotfiles & Homebrew)

OS packages and Flatpaks come from this image; user configs, CLI tools, and secrets are layered on top via **1Password** + **chezmoi** + **Homebrew**:

1. **Sign into 1Password** (already installed by the image):
   * Open 1Password and sign in
   * In **Settings → Developer**, enable **Use the SSH agent** and **Integrate with 1Password CLI** (`op`)
   * Verify SSH access works for your private dotfiles remote

2. **Bootstrap dotfiles & CLI tools with `chezmoi`** (`/usr/bin/chezmoi` is baked into the image):
   ```bash
   chezmoi init --apply <your-dotfiles-repo>
   ```
   * Choose the host role when prompted (`desktop`, `laptop`, or `server`)
   * `chezmoi apply` symlinks dotfiles and automatically runs `brew bundle --file=~/.Brewfile --no-upgrade` via its `run_onchange_` hook to install shared CLI tools (`bat`, `bbrew`, `cosign`, `zellij`, etc.)

3. **Machine-local overrides & secrets (untracked):**
   * Keep per-host SSH tweaks in `~/.ssh/config.local`
   * Keep local/secret shell environment files in `~/.config/shell/secrets.*.env` and `~/.config/shell/local.sh` (ignored by `chezmoi` — never commit secrets to either repo)

4. **Sign into cloud-synced services:**
   * Tailscale: `sudo tailscale up`
   * Firefox Sync, Fastmail, Todoist, Obsidian, Steam, etc.

---

## 3. Day-to-Day Changes

* **Add a GUI app or native OS package:** Edit [`recipes/common.yml`](recipes/common.yml), commit, and push. GitHub Actions rebuilds both variants, and machines pick up the update automatically.
* **Add a CLI tool (fast, no OS rebuild):**
  ```bash
  chezmoi edit ~/.Brewfile   # add: brew "<package>"
  chezmoi apply              # installs immediately (never uninstalls existing tools)
  ```
  Commit and push your dotfiles repo, then run `chezmoi update` on other machines.

---

## Verification

Images are signed with [Sigstore cosign](https://github.com/sigstore/cosign) using the public key in [`cosign.pub`](cosign.pub):

```bash
cosign verify --key cosign.pub ghcr.io/avsmithy/aurora-dx:latest
cosign verify --key cosign.pub ghcr.io/avsmithy/aurora-dx-nvidia:latest
```
