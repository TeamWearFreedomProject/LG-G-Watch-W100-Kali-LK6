/* SPDX-License-Identifier: MIT */
/* Stage 08A: metadata-only DRM UAPI probe; no buffers or submissions. */
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <drm/drm.h>
#include <drm/msm_drm.h>

int main(void)
{
    char name[64] = {0};
    struct drm_version version = { .name_len = sizeof(name)-1, .name = name };
    const struct { unsigned id; const char *name; } params[] = {
        {MSM_PARAM_GPU_ID, "GPU_ID"},
        {MSM_PARAM_CHIP_ID, "CHIP_ID"},
        {MSM_PARAM_GMEM_SIZE, "GMEM_SIZE_BYTES"},
        {MSM_PARAM_GMEM_BASE, "GMEM_BASE"},
        {MSM_PARAM_MAX_FREQ, "MAX_FREQ_HZ"},
        {MSM_PARAM_PRIORITIES, "PRIORITIES"},
        {MSM_PARAM_FAULTS, "FAULTS"},
        {MSM_PARAM_SUSPENDS, "SUSPENDS"},
    };
    int fd, failed = 0;
    uint64_t gpu_id = 0, chip_id = 0, max_freq = 0, gmem = 0;
    fd = open("/dev/dri/renderD128", O_RDWR | O_CLOEXEC);
    if (fd < 0) { perror("render node open"); return 1; }
    if (ioctl(fd, DRM_IOCTL_VERSION, &version) < 0) {
        perror("DRM_IOCTL_VERSION"); close(fd); return 1;
    }
    printf("DRM_DRIVER=%s %d.%d.%d\n", name, version.version_major,
           version.version_minor, version.version_patchlevel);
    if (strcmp(name, "msm")) { close(fd); return 1; }
    for (unsigned i=0; i<sizeof(params)/sizeof(params[0]); i++) {
        struct drm_msm_param p = {.pipe=MSM_PIPE_3D0,.param=params[i].id};
        if (ioctl(fd, DRM_IOCTL_MSM_GET_PARAM, &p) < 0) {
            printf("%s=ERROR(%d:%s)\n",params[i].name,errno,strerror(errno));
            failed=1; continue;
        }
        printf("%s=%" PRIu64 " (0x%" PRIx64 ")\n",params[i].name,
               (uint64_t)p.value,(uint64_t)p.value);
        if (p.param==MSM_PARAM_GPU_ID) gpu_id=p.value;
        if (p.param==MSM_PARAM_MAX_FREQ) max_freq=p.value;
        if (p.param==MSM_PARAM_CHIP_ID) chip_id=p.value;
        if (p.param==MSM_PARAM_GMEM_SIZE) gmem=p.value;
    }
    close(fd);
    printf("CHIP_ID_LOW32=0x%08" PRIx32 "\n", (uint32_t)chip_id);
    printf("SPEED_BIN=0x%04" PRIx32 "\n", (uint32_t)((chip_id >> 32) & 0xffff));
    /* A305B has no legacy revn in Linux 6.18 a3xx_catalog.c. */
    if (gpu_id != 0 || (uint32_t)chip_id != 0x03000512U ||
        gmem != 131072ULL || max_freq != 450000000ULL) {
        puts("Unexpected identity or configured maximum clock");
        failed=1;
    }
    puts(failed ? "STAGE08A_METADATA=FAIL" : "STAGE08A_METADATA=PASS");
    return failed;
}
