# Kali Dory — LG G Watch W100

**Experimental native Linux port for the LG G Watch (2014), codenamed `dory`.**

A Team Wear Freedom Project initiative to bring a minimal Kali Linux ARMhf userspace, a modern Linux kernel, and open-source GPU acceleration to the original LG G Watch.

> [!WARNING]
> Early development. No bootable image is available yet. Mainline boot, GPU acceleration, display output and suspend/resume have not been validated on Dory. Do not flash images intended for other devices.

## Target hardware

| Component | Specification |
| --- | --- |
| Device | LG G Watch W100 (dory) |
| SoC | Qualcomm APQ8026 / MSM8226 platform, SoC ID 199 |
| CPU | Quad-core ARM Cortex-A7 (ARMv7-A) |
| GPU | Adreno 305 family; exact chip ID pending |
| GPU frequencies | 200 / 320 / 450 MHz (stock kernel) |
| Memory | 512 MB RAM |
| Storage | 4 GB eMMC |
| Display | 280 × 280 LCD, NT35310, MIPI DSI command mode |
| Touch | Synaptics RMI4 over I²C |
| Accelerometer | ST LIS3DSH |
| Stock kernel | Linux 3.10.40 |

## Target software architecture

| Layer | Target |
| --- | --- |
| Userspace | Kali Linux Rolling, ARMhf, minimal installation |
| Kernel | Linux 6.18 baseline, Dory-specific device tree |
| Graphics | DRM/MSM, KMS, Mesa Freedreno, EGL/GBM |
| Interface | Lightweight watch-sized UI; Qt/QML is a candidate |
| Android compatibility layer | Not required in the intended native port |

This is an independent Linux port, not an official Kali NetHunter or NetHunter Pro image. The focus is Linux hardware bring-up, graphics, and wearable usability.

## Development status

- [x] Stock hardware identification
- [x] ARMv7 standalone userspace test on physical hardware
- [x] Stock GPU firmware inventory
- [ ] Reproducible kernel build (GitHub Actions planned)
- [ ] Dory-specific device tree
- [ ] Temporary mainline kernel boot
- [ ] USB console and minimal Kali userspace
- [ ] DRM/MSM and Freedreno offscreen rendering
- [ ] NT35310 display and touch support
- [ ] Watch-sized user interface
- [ ] Suspend/resume and gesture support

The first local kernel configuration attempt was blocked by missing host build dependencies, including Flex and Bison. No successful Linux 6.18 kernel build or native Kali boot has been demonstrated yet.

## Power management requirements

| Feature | Target default |
| --- | --- |
| Double tap to wake | Enabled |
| Double tap interval | 300 ms |
| Tilt to wake | Disabled |
| Cover to sleep | Enabled |
| Display timeout | 10 seconds |

True suspend wake via touch is a goal, subject to the controller's gesture and IRQ wake capabilities. Cover detection also requires validation. Screen blanking will be tested before deeper suspend states.

## Development principles

Use a dedicated test device, preserve existing working installations, prefer reversible temporary boot tests, and avoid bootloader modifications. Keep private identifiers and raw device logs out of the public repository. Proprietary firmware is not included in this repository; redistribution requires appropriate permission.

## References

- [Linux kernel](https://www.kernel.org/)
- [Mesa Freedreno](https://docs.mesa3d.org/drivers/freedreno.html)
- [Kali Linux](https://www.kali.org/)
- [AsteroidOS](https://asteroidos.org/)

The upstream LG G Watch R (lenok) device tree and MSM8226 support are useful references, but are not assumed to be directly compatible with Dory.

## 日本語

LG G Watch W100 (dory) に、Linux 6.18・Kali Linux ARMhf・Mesa Freedreno を用いたネイティブLinux環境を移植する実験プロジェクトです。Androidやlibhybrisに依存しない構成と、腕時計として使いやすい軽量UI、省電力機能を目指します。

現在はハードウェア調査とカーネルの初期開発段階です。実機起動可能なイメージはまだありません。

## Licensing

Upstream components retain their respective licenses. Project-specific licensing will be documented separately before code distribution.
