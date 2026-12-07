/* SPDX-License-Identifier: MIT */
#define _FILE_OFFSET_BITS 64
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>
#include <drm/drm.h>
#include <drm/drm_mode.h>
#define P(x) ((uint64_t)(uintptr_t)(x))
static int fd=-1;
static void die(const char *s){perror(s);puts("STAGE08D=FAIL");exit(1);}
static void check(int r,const char *s){if(r<0)die(s);}
int main(int argc,char **argv)
{
    setvbuf(stdout,NULL,_IOLBF,0);
    int show=argc>1;
    if(argc>3 || (show&&strcmp(argv[1],"show"))){fprintf(stderr,"usage: dory-kms [show [xrgb8888.raw]]\n");return 2;}
    uint32_t pixels[280*280];
    if(argc==3){
        FILE *f=fopen(argv[2],"rb");
        if(!f)die("frame open");
        if(fread(pixels,4,280*280,f)!=280*280||fgetc(f)!=EOF){fclose(f);puts("Bad frame size");return 1;}
        fclose(f);
    }else{
        for(unsigned y=0;y<280;y++)for(unsigned x=0;x<280;x++)
            pixels[y*280+x]=y<140?(x<140?0xffff0000:0xff00ff00):(x<140?0xff0000ff:0xffffffff);
    }
    for(unsigned i=0;i<4;i++){
        char path[40],name[32]={0};
        snprintf(path,sizeof(path),"/dev/dri/card%u",i);
        fd=open(path,O_RDWR|O_CLOEXEC);
        if(fd<0)continue;
        struct drm_version v={.name_len=sizeof(name)-1,.name=name};
        if(ioctl(fd,DRM_IOCTL_VERSION,&v)==0&&!strcmp(name,"msm-kms")){printf("KMS_NODE=%s\n",path);break;}
        close(fd);fd=-1;
    }
    if(fd<0){puts("STAGE08D=FAIL: msm-kms node missing");return 1;}
    struct drm_mode_card_res res={0};
    check(ioctl(fd,DRM_IOCTL_MODE_GETRESOURCES,&res),"GETRESOURCES");
    if(!res.count_connectors||res.count_connectors>16||!res.count_crtcs||res.count_crtcs>16){puts("STAGE08D=FAIL: resources");return 1;}
    uint32_t connectors[16]={0},crtcs[16]={0};
    res.connector_id_ptr=P(connectors);res.crtc_id_ptr=P(crtcs);
    res.count_fbs=0;res.count_encoders=0;
    check(ioctl(fd,DRM_IOCTL_MODE_GETRESOURCES,&res),"GETRESOURCES2");
    if(res.count_connectors>16||res.count_crtcs>16)return 1;
    uint32_t conn=0,crtc=0;
    struct drm_mode_modeinfo mode={0};
    for(unsigned i=0;i<res.count_connectors&&!conn;i++){
        struct drm_mode_get_connector c={.connector_id=connectors[i]};
        check(ioctl(fd,DRM_IOCTL_MODE_GETCONNECTOR,&c),"GETCONNECTOR");
        if(c.connector_type!=DRM_MODE_CONNECTOR_DSI||!c.count_modes||c.count_modes>16||!c.count_encoders||c.count_encoders>16||c.count_props>64)continue;
        struct drm_mode_modeinfo modes[16]={0};
        uint32_t enc[16]={0},props[64]={0};uint64_t vals[64]={0};
        c.modes_ptr=P(modes);c.encoders_ptr=P(enc);c.props_ptr=P(props);c.prop_values_ptr=P(vals);
        check(ioctl(fd,DRM_IOCTL_MODE_GETCONNECTOR,&c),"GETCONNECTOR2");
        if(c.count_modes>16||c.count_encoders>16||c.count_props>64)continue;
        for(unsigned j=0;j<c.count_modes;j++){
            if(modes[j].hdisplay!=280||modes[j].vdisplay!=280)continue;
            for(unsigned k=0;k<c.count_encoders&&!conn;k++){
                struct drm_mode_get_encoder e={.encoder_id=enc[k]};
                check(ioctl(fd,DRM_IOCTL_MODE_GETENCODER,&e),"GETENCODER");
                for(unsigned z=0;z<res.count_crtcs;z++)if(e.possible_crtcs&(1U<<z)){
                    conn=c.connector_id;crtc=crtcs[z];mode=modes[j];break;
                }
            }
        }
    }
    if(!conn||!crtc){puts("STAGE08D=FAIL: 280x280 DSI mode missing");return 1;}
    printf("KMS_RESOURCES=PASS\nCONNECTOR=%u CRTC=%u MODE=%ux%u CLOCK=%ukHz\n",conn,crtc,mode.hdisplay,mode.vdisplay,mode.clock);
    if(!show){close(fd);return 0;}
    struct drm_mode_crtc prior={.crtc_id=crtc};
    check(ioctl(fd,DRM_IOCTL_MODE_GETCRTC,&prior),"GETCRTC");
    if(prior.mode_valid){puts("STAGE08D=FAIL: CRTC already active; do not replace");return 1;}
    struct drm_mode_create_dumb bo={.width=280,.height=280,.bpp=32};
    check(ioctl(fd,DRM_IOCTL_MODE_CREATE_DUMB,&bo),"CREATE_DUMB");
    if(bo.pitch<1120||bo.size<(uint64_t)bo.pitch*280||bo.size>4*1024*1024){puts("Bad buffer dimensions");return 1;}
    struct drm_mode_map_dumb map={.handle=bo.handle};
    check(ioctl(fd,DRM_IOCTL_MODE_MAP_DUMB,&map),"MAP_DUMB");
    void *p=mmap(NULL,bo.size,PROT_READ|PROT_WRITE,MAP_SHARED,fd,map.offset);
    if(p==MAP_FAILED)die("mmap");
    for(unsigned y=0;y<280;y++)memcpy((char*)p+y*bo.pitch,pixels+y*280,1120);
    struct drm_mode_fb_cmd fb={.width=280,.height=280,.pitch=bo.pitch,.bpp=32,.depth=24,.handle=bo.handle};
    check(ioctl(fd,DRM_IOCTL_MODE_ADDFB,&fb),"ADDFB");
    struct drm_mode_crtc set={.crtc_id=crtc,.fb_id=fb.fb_id,.set_connectors_ptr=P(&conn),.count_connectors=1,.mode_valid=1,.mode=mode};
    check(ioctl(fd,DRM_IOCTL_MODE_SETCRTC,&set),"SETCRTC");
    puts("KMS_MODESET_ACCEPTED; observe screen for 5 seconds");
    sleep(5);
    struct drm_mode_crtc off={.crtc_id=crtc};
    check(ioctl(fd,DRM_IOCTL_MODE_SETCRTC,&off),"DISABLE_CRTC");
    check(ioctl(fd,DRM_IOCTL_MODE_RMFB,&fb.fb_id),"RMFB");
    munmap(p,bo.size);
    struct drm_mode_destroy_dumb del={.handle=bo.handle};
    check(ioctl(fd,DRM_IOCTL_MODE_DESTROY_DUMB,&del),"DESTROY_DUMB");
    close(fd);puts("STAGE08D_KMS_IOCTL=PASS (physical visibility needs confirmation)");
    return 0;
}
