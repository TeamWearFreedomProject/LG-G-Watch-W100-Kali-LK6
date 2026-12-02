# USB ADB first-boot requirements

The test host is Windows and already supports the stock watch's USB ADB interface. RNDIS and USB networking are not required or assumed. A working USB shell is a milestone before graphics, touch, or suspend tests.

## Kernel

Linux 6.18 qcom_defconfig includes the following relevant options. Verify they remain built in after any future configuration changes:

- CONFIG_USB=y
- CONFIG_USB_CHIPIDEA=y
- CONFIG_USB_CHIPIDEA_UDC=y
- CONFIG_USB_CHIPIDEA_MSM=y (verify resolved config)
- CONFIG_PHY_QCOM_USB_HS=y
- CONFIG_USB_GADGET=y
- CONFIG_USB_CONFIGFS=y
- CONFIG_USB_CONFIGFS_F_FS=y
- CONFIG_DEVTMPFS=y
- CONFIG_BLK_DEV_INITRD=y (verify resolved config)

The Lenok reference DTS enables USB peripheral mode. The Dory-specific USB PHY, regulator and VBUS configuration must be checked independently. A successful kernel build does not prove the UDC works.

## Userspace

Use the native Kali ARMhf adbd package and its ConfigFS/FunctionFS support, not the Android framework. For an early RAM-boot test, include the daemon and dependencies in the temporary userspace, mount the necessary virtual filesystems, and start the USB debug service before graphics. Ensure the daemon is ready before binding the gadget to the UDC. For the later Kali rootfs, integrate the packaged service and validate its startup ordering. Use USB only, restrict access to the owner's trusted ADB host key, and verify that unauthorized hosts cannot access a shell. Never publish host keys or device identifiers. Disable network debugging and do not expose a TCP ADB listener.

Windows may require driver matching for the new gadget USB identifiers; stock ADB working does not guarantee a new gadget enumerates identically.

## Acceptance criteria

1. A Dory-specific temporary boot image starts on the dedicated test watch.
2. The USB peripheral controller and FunctionFS enumerate correctly.
3. Windows platform-tools recognizes the USB device without RNDIS.
4. An authorized host can run adb -d shell, uname -a, and cat /etc/os-release (once Kali userspace is in use).
5. Reconnecting the cable works; no network ADB listener is active.
6. Only after USB diagnostics work, proceed to DRM/GPU/display and sleep tests.

No bootloader changes or flashing of Lenok reference images. Do not modify the separate working Ubuntu Touch watch. Keep automatic suspend disabled during initial bring-up.

## References

- https://archive.kali.org/kali/pool/main/a/android-platform-tools/
- https://sources.debian.org/src/android-platform-tools/34.0.5-12~bpo12%2B1/debian/README.adbd

Status: requirements recorded; Dory DTS, early userspace and physical USB enumeration remain unimplemented/unverified.
