/* SPDX-License-Identifier: MIT */
/* GBM render-node EGL test; a single 280x280 offscreen clear and readback. */
#include <dlfcn.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <gbm.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"STAGE08C=FAIL: %s\n",#x); return 1; } } while(0)
#define LOAD(h,n) __typeof__(&n) p_##n = (__typeof__(&n))dlsym(h,#n); CHECK(p_##n)
int main(void) {
    setvbuf(stdout,NULL,_IOLBF,0);
    alarm(20);
    int fd=open("/dev/dri/renderD128",O_RDWR|O_CLOEXEC);
    CHECK(fd>=0);
    void *gbm=dlopen("libgbm.so.1",RTLD_NOW|RTLD_LOCAL);
    void *egl=dlopen("libEGL.so.1",RTLD_NOW|RTLD_LOCAL);
    void *gles=dlopen("libGLESv2.so.2",RTLD_NOW|RTLD_LOCAL);
    CHECK(gbm&&egl&&gles);
    LOAD(gbm,gbm_create_device); LOAD(gbm,gbm_device_destroy);
    LOAD(egl,eglGetPlatformDisplay); LOAD(egl,eglInitialize);
    LOAD(egl,eglBindAPI); LOAD(egl,eglChooseConfig); LOAD(egl,eglCreateContext);
    LOAD(egl,eglMakeCurrent); LOAD(egl,eglDestroyContext); LOAD(egl,eglTerminate);
    LOAD(egl,eglQueryString);
    LOAD(gles,glGetString); LOAD(gles,glGetError);
    LOAD(gles,glGenTextures); LOAD(gles,glBindTexture); LOAD(gles,glTexImage2D);
    LOAD(gles,glTexParameteri); LOAD(gles,glGenFramebuffers); LOAD(gles,glBindFramebuffer);
    LOAD(gles,glFramebufferTexture2D); LOAD(gles,glCheckFramebufferStatus);
    LOAD(gles,glViewport); LOAD(gles,glClearColor); LOAD(gles,glClear);
    LOAD(gles,glReadPixels); LOAD(gles,glFinish);
    LOAD(gles,glDeleteFramebuffers); LOAD(gles,glDeleteTextures);
    struct gbm_device *g=p_gbm_create_device(fd);
    CHECK(g);
    EGLDisplay d=p_eglGetPlatformDisplay(EGL_PLATFORM_GBM_KHR,g,NULL);
    CHECK(d!=EGL_NO_DISPLAY);
    EGLint major,minor;
    CHECK(p_eglInitialize(d,&major,&minor));
    printf("EGL_VERSION=%d.%d\n",major,minor);
    const char *ext=p_eglQueryString(d,EGL_EXTENSIONS);
    CHECK(ext&&strstr(ext,"EGL_KHR_surfaceless_context"));
    CHECK(p_eglBindAPI(EGL_OPENGL_ES_API));
    EGLint attrs[]={EGL_SURFACE_TYPE,0,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES2_BIT,
        EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,8,EGL_NONE};
    EGLConfig cfg; EGLint count;
    CHECK(p_eglChooseConfig(d,attrs,&cfg,1,&count)&&count>0);
    EGLint ca[]={EGL_CONTEXT_CLIENT_VERSION,2,EGL_NONE};
    EGLContext ctx=p_eglCreateContext(d,cfg,EGL_NO_CONTEXT,ca);
    CHECK(ctx!=EGL_NO_CONTEXT);
    CHECK(p_eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,ctx));
    const char *renderer=(const char *)p_glGetString(GL_RENDERER);
    const char *version=(const char *)p_glGetString(GL_VERSION);
    CHECK(renderer&&version);
    printf("GL_RENDERER=%s\nGL_VERSION=%s\n",renderer,version);
    CHECK(strstr(renderer,"Adreno")||strstr(renderer,"FD305")||strstr(renderer,"freedreno"));
    CHECK(!strstr(renderer,"llvmpipe")&&!strstr(renderer,"softpipe")&&!strstr(renderer,"Software"));
    GLuint tex=0,fbo=0;
    p_glGenTextures(1,&tex); p_glBindTexture(GL_TEXTURE_2D,tex);
    p_glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    p_glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    p_glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA,280,280,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);
    p_glGenFramebuffers(1,&fbo); p_glBindFramebuffer(GL_FRAMEBUFFER,fbo);
    p_glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex,0);
    CHECK(p_glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE);
    p_glViewport(0,0,280,280); p_glClearColor(1.0f,0.0f,1.0f,1.0f);
    p_glClear(GL_COLOR_BUFFER_BIT);
    unsigned char pixels[280*280*4]={0};
    p_glReadPixels(0,0,280,280,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
    p_glFinish();
    CHECK(p_glGetError()==GL_NO_ERROR);
    for(unsigned i=0;i<sizeof(pixels);i+=4)
        CHECK(pixels[i]==255&&pixels[i+1]==0&&pixels[i+2]==255&&pixels[i+3]==255);
    printf("PIXELS=78400/78400 RGBA=ff00ffff\n");
    FILE *f=fopen("/tmp/dory-frame.raw","wb");
    CHECK(f);
    for(unsigned i=0;i<sizeof(pixels);i+=4){
        uint32_t v=0xff000000U|((uint32_t)pixels[i]<<16)|((uint32_t)pixels[i+1]<<8)|pixels[i+2];
        CHECK(fwrite(&v,4,1,f)==1);
    }
    CHECK(fclose(f)==0);
    p_glDeleteFramebuffers(1,&fbo); p_glDeleteTextures(1,&tex);
    CHECK(p_eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT));
    CHECK(p_eglDestroyContext(d,ctx)); CHECK(p_eglTerminate(d));
    p_gbm_device_destroy(g); close(fd); alarm(0);
    puts("STAGE08D_GPU_FRAME=PASS");
    return 0;
}
