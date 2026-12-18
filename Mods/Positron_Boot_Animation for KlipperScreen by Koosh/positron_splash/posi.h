/* Shared: load the packed animation and pick the frame for "now". */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#include <time.h>
#include <signal.h>
#include <dirent.h>
static int W, H, N, MS; static uint8_t **F; static uint32_t *FL; static double T0;
static double now(void){ struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec+t.tv_nsec/1e9; }
static int load(const char *p){
  FILE *f=fopen(p,"rb"); uint32_t h[5]; if(!f) return -1;
  if(fread(h,4,5,f)!=5||h[0]!=0x49534f50||!h[1]||h[1]>8192||!h[2]||h[2]>8192||!h[3]||h[3]>100000||!h[4]) return -1;
  W=h[1];H=h[2];N=h[3];MS=h[4]; F=calloc(N,sizeof*F); FL=calloc(N,4); if(!F||!FL) return -1;
  for(int i=0;i<N;i++){ if(fread(&FL[i],4,1,f)!=1||!(F[i]=malloc(FL[i]+1))||fread(F[i],1,FL[i],f)!=FL[i]) return -1; }
  fclose(f); return 0; }
/* every player shares one start time, so handovers carry on mid-animation */
static void sync_start(void){ FILE *f=fopen("/run/positron.t0","r"); T0=now();
  if(f){ double v; if(fscanf(f,"%lf",&v)==1&&v<=T0) T0=v; fclose(f); }
  else if((f=fopen("/run/positron.t0","w"))){ fprintf(f,"%f",T0); fclose(f);} }
/* plays once, then holds the finished logo */
static int cur(void){ double f=(now()-T0)*1000/MS; return f>=N-1?N-1:(int)f; }
static int played(void){ return (now()-T0)*1000>=(double)N*MS; }
static void decode(int i,uint32_t *o){ size_t n=(size_t)W*H,k=0; uint8_t *p=F[i],*e=p+FL[i];
  for(;p+5<=e;p+=5){ uint32_t c=p[0]|p[1]<<8,v=(uint32_t)p[2]<<16|p[3]<<8|p[4]; while(c--&&k<n) o[k++]=v; } }
/* the X player runs as a normal user and may not signal the root boot player,
   so it leaves a note that the boot player checks before every frame */
#define NOTE "/dev/shm/positron.stop"
static void stop_others(const char *name){ DIR *d=opendir("/proc"); struct dirent *e; if(!d) return;
  while((e=readdir(d))){ int p=atoi(e->d_name); char b[64],c[64]=""; if(p<=1||p==getpid()) continue;
    snprintf(b,64,"/proc/%d/comm",p); FILE *f=fopen(b,"r"); if(!f) continue;
    if(fscanf(f,"%63s",c)==1&&!strcmp(c,name)) { kill(p,SIGTERM); }
    fclose(f); }
  closedir(d); }
