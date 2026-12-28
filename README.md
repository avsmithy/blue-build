# Personal Aurora Images &nbsp; [![bluebuild build badge](https://github.com/avsmithy/blue-build/actions/workflows/build.yml/badge.svg)](https://github.com/avsmithy/blue-build/actions/workflows/build.yml)

Custom [BlueBuild](https://blue-build.org/) images based on Universal Blue's Aurora DX (`stable`).

## Variants

| Variant | Base image | Image URL |
| --- | --- | --- |
| `aurora-dx` | `ghcr.io/ublue-os/aurora-dx:stable` | `ghcr.io/avsmithy/aurora-dx:latest` |
| `aurora-dx-nvidia` | `ghcr.io/ublue-os/aurora-dx-nvidia-open:stable` | `ghcr.io/avsmithy/aurora-dx-nvidia:latest` |

## Installation / Rebase

Replace `<variant>` with `aurora-dx` or `aurora-dx-nvidia`:

1. Rebase to the unsigned image first (installs signing keys & policy):
   ```bash
   sudo bootc switch ghcr.io/avsmithy/<variant>:latest
   systemctl reboot
   ```
2. After reboot, switch to enforce signature verification:
   ```bash
   sudo bootc switch --enforce-container-sigpolicy ghcr.io/avsmithy/<variant>:latest
   systemctl reboot
   ```

## Verification

```bash
cosign verify --key cosign.pub ghcr.io/avsmithy/aurora-dx:latest
cosign verify --key cosign.pub ghcr.io/avsmithy/aurora-dx-nvidia:latest
```
