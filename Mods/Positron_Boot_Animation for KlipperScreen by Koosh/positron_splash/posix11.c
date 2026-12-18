/* posix11 ANIM SECONDS - same animation inside X, until KlipperScreen's window covers it */
#include "posi.h"
#include <X11/Xlib.h>
#include <X11/Xutil.h>
static int noerr(Display *d,XErrorEvent *e){(void)d;(void)e;return 0;}
int main(int c,char **a){ if(c<3||load(a[1])) return 1; double lim=now()+atof(a[2]),cov=0; Display *d=XOpenDisplay(0); if(!d) return 1; XSetErrorHandler(noerr);
  (void)stop_others; int s=DefaultScreen(d),X=DisplayWidth(d,s),Y=DisplayHeight(d,s); Window r=RootWindow(d,s);
  XSetWindowAttributes w={0}; w.override_redirect=True; w.background_pixel=0; char z[1]={0}; XColor k={0};
  Pixmap p=XCreateBitmapFromData(d,r,z,1,1); w.cursor=XCreatePixmapCursor(d,p,p,&k,&k,0,0);
  w.background_pixmap=None;
  Window q=XCreateWindow(d,r,0,0,X,Y,0,CopyFromParent,InputOutput,CopyFromParent,CWOverrideRedirect|CWBackPixmap|CWCursor,&w);
  Visual *v=DefaultVisual(d,s); int dep=DefaultDepth(d,s); XImage *im=XCreateImage(d,v,dep,ZPixmap,0,0,W,H,32,0); if(!im) return 1;
  im->data=malloc((size_t)im->bytes_per_line*H); uint32_t *o=malloc((size_t)W*H*4); if(!o||!im->data) return 1;
  GC g=DefaultGC(d,s); sync_start(); XLowerWindow(d,q); XMapWindow(d,q); XSetForeground(d,g,0);
  int ox=(X-W)/2,oy=(Y-H)/2,last=-1,first=1; int fast=im->bits_per_pixel==32&&im->red_mask==0xff0000&&im->blue_mask==0xff;
  while(now()<lim){ int i=cur();
    if(i!=last){ last=i; decode(i,o);
      if(fast) for(int y=0;y<H;y++) memcpy(im->data+(size_t)y*im->bytes_per_line,o+(size_t)y*W,(size_t)W*4);
      else for(int y=0;y<H;y++) for(int x=0;x<W;x++){ uint32_t t=o[(size_t)y*W+x]; XPutPixel(im,x,y,dep==16?((t>>8)&0xf800)|((t>>5)&0x7e0)|((t>>3)&0x1f):t); }
      if(first&&(ox>0||oy>0)) XFillRectangle(d,q,g,0,0,X,Y);
      XPutImage(d,q,g,im,0,0,ox,oy,W,H); XSync(d,False);
      if(first){first=0; FILE *t=fopen(NOTE,"w"); if(t) fclose(t); fprintf(stderr,"%.2f s  X player on screen (%dx%d)\n",now(),X,Y);} }
    Window rr,pp,*ch; unsigned n; int hit=0;
    if(XQueryTree(d,r,&rr,&pp,&ch,&n)){ for(unsigned j=n;j-->0&&ch[j]!=q;){ XWindowAttributes t;
        if(XGetWindowAttributes(d,ch[j],&t)&&t.map_state==IsViewable&&t.class==InputOutput&&t.width>=X*3/4&&t.height>=Y*3/4) hit=1; } if(ch) XFree(ch); }
    if(hit&&!cov) { cov=now(); fprintf(stderr,"%.2f s  KlipperScreen window open\n",cov); }
    if(hit&&!played()) { XRaiseWindow(d,q); XSync(d,False); }   /* finish the one full play first */
    if(cov&&now()-cov>1.0&&played()) break;
    usleep(15000); }
  return 0; }
