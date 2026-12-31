# Custom BlueBuild (Aurora DX) &nbsp; [![bluebuild build badge](https://github.com/avsmithy/blue-build/actions/workflows/build.yml/badge.svg)](https://github.com/avsmithy/blue-build/actions/workflows/build.yml)

Personal custom [BlueBuild](https://blue-build.org/) OS images based on Universal Blue's **Aurora DX** (`stable`), built nightly via GitHub Actions and published to GHCR.

See [`recipes/common.yml`](recipes/common.yml) for the current list of native packages, COPRs, and default Flatpaks, and [`files/system/usr/share/ublue-os/just/60-custom.just`](files/system/usr/share/ublue-os/just/60-custom.just) for custom `ujust` recipes.

## Image Variants

| Variant | Base Image | Published Image |
| --- | --- | --- |
| `aurora-dx` | `ghcr.io/ublue-os/aurora-dx:stable` | `ghcr.io/avsmithy/aurora-dx:latest` |
| `aurora-dx-nvidia` | `ghcr.io/ublue-os/aurora-dx-nvidia-open:stable` | `ghcr.io/avsmithy/aurora-dx-nvidia:latest` |

---

## 1. Rebase an Existing Machine

Replace `<variant>` with `aurora-dx` (Intel/AMD) or `aurora-dx-nvidia` (Nvidia).

1. Rebase to the unsigned image first (installs the signing key and policy):
   ```bash
   sudo bootc switch ghcr.io/avsmithy/<variant>:latest
   systemctl reboot
   ```
2. After rebooting, switch to enforce container signature verification:
   ```bash
   sudo bootc switch --enforce-container-sigpolicy ghcr.io/avsmithy/<variant>:latest
   systemctl reboot
   ```
3. *(Optional, one-time on existing installs)* Prune unwanted default Aurora Flatpaks:
   ```bash
   ujust clean-flatpaks
   ```

---

## 2. Dell Precision 5490 Hardware Fixes (Opt-In)

Hardware-specific fixes (I2C touchpad udev rule, `libinput` Cirque touchpad palm-bit quirk, `libcamera` OV01A10 CCM color tuning, WirePlumber Mesa EGL override, and on-demand Intel VA-API denoised PipeWire/IPU6 → `v4l2loopback` webcam relay) are staged in the image but **not enabled by default**.

Enable on a Precision 5490:
```bash
ujust setup-precision-5490
```

Disable / remove:
```bash
ujust remove-precision-5490
```

---

## 3. New Machine Setup (Secrets, Dotfiles & Homebrew)

OS packages and Flatpaks come from this image; dotfiles, CLI tools, and secrets are layered on top via **1Password**, **chezmoi**, and **Homebrew**:

1. **Sign into 1Password** (preinstalled):
   * Open 1Password and sign in
   * In **Settings → Developer**, enable **Use the SSH agent** and **Integrate with 1Password CLI** (`op`)

2. **Bootstrap dotfiles & CLI tools with `chezmoi`** (`/usr/bin/chezmoi` is preinstalled):
   ```bash
   chezmoi init --apply <your-dotfiles-repo>
   ```
   * Choose the host role when prompted (`desktop`, `laptop`, or `server`)
   * `chezmoi apply` symlinks dotfiles and automatically runs `brew bundle --file=~/.Brewfile --no-upgrade` via its `run_onchange_` hook (install-only; never uninstalls existing tools)

3. **Machine-local overrides & secrets (untracked):**
   * Per-host SSH overrides: `~/.ssh/config.local`
   * Local/secret shell env files: `~/.config/shell/secrets.*.env` and `~/.config/shell/local.sh`

4. **Sign into services:** `sudo tailscale up`, browser sync, etc.

---

## 4. Day-to-Day Changes

* **OS packages / default Flatpaks:** Edit [`recipes/common.yml`](recipes/common.yml), commit, and push. Machines pick up changes on their next OS update.
* **CLI tools (fast, no OS rebuild):**
  ```bash
  chezmoi edit ~/.Brewfile   # add: brew "<package>"
  chezmoi apply              # installs immediately
  ```
  Commit and push your dotfiles repo, then run `chezmoi update` on other machines.

---

## Verification

Images are signed with [Sigstore cosign](https://github.com/sigstore/cosign) using [`cosign.pub`](cosign.pub):

```bash
cosign verify --key cosign.pub ghcr.io/avsmithy/aurora-dx:latest
cosign verify --key cosign.pub ghcr.io/avsmithy/aurora-dx-nvidia:latest
```
