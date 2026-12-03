# Stage 05: RAM-only Kali userspace

This development bundle uses the exact Stage 04B RNDIS boot image from run 47039335936. The Linux kernel, DTB, USB detection and adbd remain unchanged. The additional rootfs is ordinary Kali ARMhf general-purpose userspace, not a separate kernel or boot partition. No eMMC partitions are mounted or flashed.

## Windows / PowerShell

Extract the entire Actions artifact into a directory accessible to adb. If Stage 04B is already running, skip the fastboot command. Otherwise, use the separate test watch and RAM boot only.

```powershell
.\fastboot.exe boot kali-dory-stage04b-adb-rndis-NOT-FOR-FLASH.img
.\adb.exe devices
.\adb.exe shell /bin/busybox touch /run/stage04b.keep
.\adb.exe push stage05-rootfs.tar.gz /tmp/
.\adb.exe push stage05-rootfs.sha256 /tmp/
.\adb.exe push stage05-load.sh /tmp/
.\adb.exe shell /bin/sh /tmp/stage05-load.sh
.\adb.exe shell
```

Inside the watch shell:

```sh
/bin/busybox chroot /run/stage05-root /bin/bash
cat /etc/os-release
uname -a
dpkg --print-architecture
apt --version
python3 --version
free -m
exit
```

The rootfs is loaded into a 256 MiB bounded tmpfs. The loader requires at least 300 MiB available after archive transfer and checks SHA-256. The compressed archive is removed from the watch after successful extraction. It stays on the PC. All changes disappear on reboot.

This is an offline development rootfs, not a complete boot-to-systemd distribution. APT package metadata is included but package lists are deliberately cleared; no default gateway, DNS setup, network service or package download is configured. The shell remains in the existing ADB network namespace; USB Ethernet inspection can be done from the original Stage 04B shell. A chroot is not a security boundary.

The Stage 04B image has physical USB keyless root access; use only with trusted computers, not as a public release or on an unknown USB port. The authenticated Stage 04 remains unchanged. Do not flash. If loading fails, reboot to clear RAM and return to the original OS. Do not attempt to mount storage or install additional packages until RAM capacity has been verified.

CI verifies ARMhf packages, BusyBox extraction, archive limits and checksums. Actual memory consumption and hardware execution require testing on Dory.
