#include <stdlib.h>
#include <math.h>
#include <string.h>
// aligns b (m frames) to a (n frames), d features; out[i] = frame of b that belongs to frame i of a
void dtw(const float*a,int n,const float*b,int m,int d,int*out){
  float*D=malloc(sizeof(float)*(size_t)(n+1)*(m+1)); unsigned char*T=malloc((size_t)(n+1)*(m+1)); int W=m+1;
  for(int j=0;j<=m;j++)D[j]=1e30f; D[0]=0; float r=(float)m/n; int band=m/4+60;
  for(int i=1;i<=n;i++){ float*p=D+(size_t)(i-1)*W,*q=D+(size_t)i*W; for(int j=0;j<=m;j++)q[j]=1e30f; int c=(int)(i*r),lo=c-band,hi=c+band; if(lo<1)lo=1; if(hi>m)hi=m;
    for(int j=lo;j<=hi;j++){ float s=0; const float*x=a+(size_t)(i-1)*d,*y=b+(size_t)(j-1)*d; for(int k=0;k<d;k++){float e=x[k]-y[k]; s+=e*e;} s=sqrtf(s);
      float A=p[j-1]+s*1.0f,B=p[j]+s*1.15f,C=q[j-1]+s*1.15f; if(A<=B&&A<=C){q[j]=A;T[(size_t)i*W+j]=0;}else if(B<=C){q[j]=B;T[(size_t)i*W+j]=1;}else{q[j]=C;T[(size_t)i*W+j]=2;} } }
  int i=n,j=m; while(i>0&&j>0){ out[i-1]=j-1; unsigned char t=T[(size_t)i*W+j]; if(t==0){i--;j--;}else if(t==1)i--;else j--; } while(i>0)out[--i]=0; free(D);free(T); }
