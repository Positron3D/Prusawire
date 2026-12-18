/* posifb ANIM SECONDS - draws straight to the screen, from the first moment it exists */
#include "posi.h"
#include <fcntl.h>
#include <errno.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/fb.h>
static volatile sig_atomic_t quit; static void onsig(int s){(void)s;quit=1;}
static struct fb_var_screeninfo v; static struct fb_fix_screeninfo x; static uint8_t *m; static size_t ml,oml; static int fd=-1;
static int openfb(void){ int f=open("/dev/fb0",O_RDWR|O_CLOEXEC); if(f<0) return -1;
  if(ioctl(f,FBIOGET_VSCREENINFO,&v)||ioctl(f,FBIOGET_FSCREENINFO,&x)||(v.bits_per_pixel!=16&&v.bits_per_pixel!=32)){close(f);return -1;}
  ml=(size_t)x.line_length*v.yres_virtual; uint8_t *q=mmap(0,ml,PROT_READ|PROT_WRITE,MAP_SHARED,f,0);
  if(q==MAP_FAILED){close(f);return -1;}
  if(m){munmap(m,oml);close(fd);} m=q; oml=ml; fd=f; return 0; }
static void draw(const uint32_t *s){ int X=v.xres,Y=v.yres,ox=(X-W)/2,oy=(Y-H)/2,B=v.bits_per_pixel/8; static uint8_t row[8192*4];
  for(int y=0;y<Y;y++){ int sy=y-oy; memset(row,0,(size_t)X*B);
    if(sy>=0&&sy<H) for(int i=0;i<X;i++){ int sx=i-ox; if(sx<0||sx>=W) continue; uint32_t c=s[(size_t)sy*W+sx]; uint8_t r=c>>16,g=c>>8,b=c;
      uint32_t p=(uint32_t)(r>>(8-v.red.length))<<v.red.offset|(uint32_t)(g>>(8-v.green.length))<<v.green.offset|(uint32_t)(b>>(8-v.blue.length))<<v.blue.offset;
      if(B==4) ((uint32_t*)row)[i]=p; else ((uint16_t*)row)[i]=p; }
    memcpy(m+(size_t)(y+v.yoffset)*x.line_length+(size_t)v.xoffset*B,row,(size_t)X*B); } }
int main(int c,char **a){ if(c<3||load(a[1])) return 1; double lim=now()+atof(a[2]);
  signal(SIGTERM,onsig); signal(SIGINT,onsig); signal(SIGHUP,SIG_IGN);
  uint32_t *o=malloc((size_t)W*H*4); int last=-1,first=1; if(!o) return 1;
  (void)played;
  while(!quit&&now()<lim&&openfb()) usleep(20000);
  if(!m) return 0;
  if(v.xres>8192) return 1;
  sync_start();
  for(long k=0;!quit&&now()<lim;k++){
    if(!access(NOTE,F_OK)) break;
    /* never put the console in KD_GRAPHICS: the kernel then refuses VT switches and X hangs.
       Redrawing every 20 ms covers any console text instead. */
    if(k%10==0){ struct fb_var_screeninfo t; if(ioctl(fd,FBIOGET_VSCREENINFO,&t)||t.xres!=v.xres||t.yres!=v.yres||k%50==0) openfb(); }
    int i=cur(); if(i!=last){decode(i,o);last=i;} draw(o);
    if(first){ first=0; stop_others("posifb"); FILE *l=fopen("/run/positron.log","a");
      if(l){fprintf(l,"%.2f s  boot player on screen (%dx%d)\n",now(),v.xres,v.yres);fclose(l);} }
    usleep(20000); }
  return 0; }
