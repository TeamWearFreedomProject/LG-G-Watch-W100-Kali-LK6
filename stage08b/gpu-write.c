/* SPDX-License-Identifier: MIT */
/* One GPU write into an owned GEM buffer. No arbitrary addresses or repeats. */
#define _FILE_OFFSET_BITS 64
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <drm/drm.h>
#include <drm/msm_drm.h>
static int fd=-1;
static void die(const char *msg) { perror(msg); puts("STAGE08B=FAIL"); exit(1); }
static void ck(int ret, const char *msg) { if(ret<0) die(msg); }
static struct drm_msm_timespec deadline(void) {
    struct timespec t;
    ck(clock_gettime(CLOCK_MONOTONIC,&t),"clock");
    return (struct drm_msm_timespec){t.tv_sec+3,t.tv_nsec};
}
static uint64_t param(unsigned id) {
    struct drm_msm_param p={.pipe=MSM_PIPE_3D0,.param=id};
    ck(ioctl(fd,DRM_IOCTL_MSM_GET_PARAM,&p),"GET_PARAM");
    return p.value;
}
static uint64_t info(uint32_t h,unsigned id) {
    struct drm_msm_gem_info i={.handle=h,.info=id};
    ck(ioctl(fd,DRM_IOCTL_MSM_GEM_INFO,&i),"GEM_INFO");
    return i.value;
}
static uint32_t alloc(void) {
    struct drm_msm_gem_new n={.size=4096,.flags=MSM_BO_WC};
    ck(ioctl(fd,DRM_IOCTL_MSM_GEM_NEW,&n),"GEM_NEW");
    return n.handle;
}
static void prep(uint32_t h,unsigned op) {
    struct drm_msm_gem_cpu_prep p={.handle=h,.op=op,.timeout=deadline()};
    ck(ioctl(fd,DRM_IOCTL_MSM_GEM_CPU_PREP,&p),"CPU_PREP");
}
static void fini(uint32_t h) {
    struct drm_msm_gem_cpu_fini f={.handle=h};
    ck(ioctl(fd,DRM_IOCTL_MSM_GEM_CPU_FINI,&f),"CPU_FINI");
}
static volatile uint32_t *map(uint32_t h) {
    void *p=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_SHARED,fd,(off_t)info(h,MSM_INFO_GET_OFFSET));
    if(p==MAP_FAILED) die("mmap");
    return p;
}
static void close_bo(uint32_t h) {
    struct drm_gem_close c={.handle=h};
    ck(ioctl(fd,DRM_IOCTL_GEM_CLOSE,&c),"GEM_CLOSE");
}
int main(void) {
    setvbuf(stdout,NULL,_IOLBF,0);
    unlink("/run/stage08b.pass");
    fd=open("/dev/dri/renderD128",O_RDWR|O_CLOEXEC);
    ck(fd,"open render node");
    if((uint32_t)param(MSM_PARAM_CHIP_ID)!=0x03000512U ||
       param(MSM_PARAM_MAX_FREQ)!=450000000ULL || param(MSM_PARAM_FAULTS)!=0) {
        puts("STAGE08B=FAIL: unexpected GPU metadata or existing faults"); return 1;
    }
    uint32_t cmd=alloc(),dst=alloc();
    volatile uint32_t *c=map(cmd),*d=map(dst);
    uint64_t addr=info(dst,MSM_INFO_GET_IOVA);
    if(!addr || addr>UINT32_MAX-4095 || (addr&4095)) {
        puts("STAGE08B=FAIL: invalid assigned IOVA"); return 1;
    }
    printf("GEM_ALLOC=PASS\nTARGET_IOVA=0x%" PRIx64 "\n",addr);
    prep(dst,MSM_PREP_WRITE);
    d[0]=0x11223344;
    d[1]=0xabcdef01;
    fini(dst);
    prep(cmd,MSM_PREP_WRITE);
    /* A3xx CP_MEM_WRITE type-3 packet: two payload dwords (address, value).
     * Address supplied by GEM relocation, not a fixed physical address. */
    c[0]=0xc0013d00U;
    c[1]=0;
    c[2]=0x57415443U;
    fini(cmd);
    struct drm_msm_gem_submit_reloc reloc={.submit_offset=4,.reloc_idx=1,.reloc_offset=0};
    struct drm_msm_gem_submit_bo bos[2]={
        {.flags=MSM_SUBMIT_BO_READ,.handle=cmd},
        {.flags=MSM_SUBMIT_BO_WRITE,.handle=dst},
    };
    struct drm_msm_gem_submit_cmd sc={.type=MSM_SUBMIT_CMD_BUF,.submit_idx=0,
        .size=12,.nr_relocs=1,.relocs=(uintptr_t)&reloc};
    struct drm_msm_gem_submit s={.flags=MSM_PIPE_3D0|MSM_SUBMIT_FENCE_FD_OUT,
        .nr_bos=2,.nr_cmds=1,.bos=(uintptr_t)bos,.cmds=(uintptr_t)&sc,.fence_fd=-1,.queueid=0};
    ck(ioctl(fd,DRM_IOCTL_MSM_GEM_SUBMIT,&s),"GEM_SUBMIT");
    printf("SUBMIT=PASS fence=%u\n",s.fence);
    if(s.fence_fd<0) { puts("STAGE08B=FAIL: no fence fd"); return 1; }
    struct pollfd p={.fd=s.fence_fd,.events=POLLIN};
    int n=poll(&p,1,3000);
    if(n!=1 || p.revents!=POLLIN) { puts("STAGE08B=FAIL: fence timeout/error; do not retry"); return 1; }
    close(s.fence_fd);
    prep(dst,MSM_PREP_READ);
    uint32_t actual=d[0],guard=d[1];
    fini(dst);
    printf("GPU_WRITE=0x%08" PRIx32 "\nGUARD=0x%08" PRIx32 "\n",actual,guard);
    uint64_t faults=param(MSM_PARAM_FAULTS);
    printf("FAULTS=%" PRIu64 "\n",faults);
    if(actual!=0x57415443U || guard!=0xabcdef01U || faults) {
        puts("STAGE08B=FAIL: readback or fault"); return 1;
    }
    ck(munmap((void *)c,4096),"munmap cmd");
    ck(munmap((void *)d,4096),"munmap dst");
    close_bo(cmd); close_bo(dst); close(fd);
    FILE *f=fopen("/run/stage08b.pass","w");
    if(!f) die("marker");
    if(fputs("STAGE08B=PASS\n",f)<0 || fclose(f)) die("marker write");
    puts("STAGE08B=PASS");
    return 0;
}
