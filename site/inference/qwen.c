// OrderDesk v6. Evaluation only. Qwen2.5 3B, MLX affine int4 base + PEFT rank-8 updates.
#include <wasm_simd128.h>
typedef unsigned short half;
typedef unsigned int u32;
typedef float vec __attribute__((vector_size(16)));
extern float expf(float);
extern float cosf(float);
extern float sinf(float);
extern void progress(int);
#define N 192
#define D 2048
#define H 11008
#define KV 256
static float f[65536], x[N*D], tmp[N*D], q[N*D], out[N*D], gate[N*H], up[N*H];
static float k[36][N*KV],v[36][N*KV],scratch[H],theta[64],logits[6];
static int ids[N],choices[6];
typedef struct {u32 *w; half *s,*b,*bias;float *a,*l;} Mat;
static Mat table[1+36*7];
static half *norms[73];
extern char __heap_base;
u32 heap(){ return (u32)&__heap_base; }
int *tokens(){return ids;}
int *answers(){return choices;}
void mat(int i,u32*w,half*s,half*b,half*bias,float*a,float*l){table[i]=(Mat){w,s,b,bias,a,l};}
void norm(int i,half*w){norms[i]=w;}
void init(){
 for(int i=0;i<65536;i++){
  int e=(i>>10)&31,m=i&1023;
  union{u32 i;float x;} z={((e+112)<<23)|(m<<13)};
  f[i]=(i&32768?-1:1)*(e?z.x:m*0x1p-24f);
 }
 theta[0]=1;
 for(int j=1;j<64;j++)theta[j]=theta[j-1]*0.8058421877614819f;
}
static inline float dot(float *a,float*b,int n){
 vec sum={0};
 for(int i=0;i<n;i+=4)sum+=*(vec*)(a+i)**(vec*)(b+i);
 return sum[0]+sum[1]+sum[2]+sum[3];
}
static void unpack(Mat m,int r,int n,float* row){
 for(int g=0;g<n/64;g++){
  int group=r*(n/64)+g;
  float scale=f[m.s[group]],bias=f[m.b[group]];
  for(int j=0;j<8;j++){
   u32 u=m.w[group*8+j];
   for(int z=0;z<8;z++){*row++=(u&15)*scale+bias;u>>=4;}
  }
 }
}
static void linear(int idx,float *a,int n,float *b,int m,int len){
 Mat t=table[idx];
 float small[N][8];
 if(t.a)for(int i=0;i<len;i++)for(int j=0;j<8;j++)small[i][j]=dot(a+i*n,t.a+j*n,n);
 for(int r=0;r<m;r++){
  unpack(t,r,n,scratch);
  float bias=t.bias?f[t.bias[r]]:0;
  for(int i=0;i<len;i++){
   float y=bias+dot(a+i*n,scratch,n);
   if(t.a)y+=2*dot(small[i],t.l+r*8,8);
   b[i*m+r]=y;
  }
 }
}
static void rms(float *a,float *b,int idx,int len){
 for(int i=0;i<len;i++,a+=D,b+=D){
  float scale=1/__builtin_sqrtf(dot(a,a,D)/D+1e-6f);
  for(int j=0;j<D;j++)b[j]=a[j]*scale*f[norms[idx][j]];
 }
}
static void rotate(float *a,int heads,int pos){
 for(int j=0;j<64;j++){
  float c=cosf(pos*theta[j]),s=sinf(pos*theta[j]);
  for(int h=0;h<heads;h++){
   float *z=a+128*h+j,lo=z[0],hi=z[64];
   z[0]=lo*c-hi*s;z[64]=lo*s+hi*c;
  }
 }
}
static void attend(int l,int start,int len){
 for(int i=0;i<len;i++){
  int pos=start+i;
  rotate(q+i*D,16,pos);rotate(k[l]+pos*KV,2,pos);
  for(int h=0;h<16;h++){
   int off=h/8*128;
   float scores[N],max=-1e30f,total=0;
   for(int j=0;j<=pos;j++){
    scores[j]=dot(q+i*D+h*128,k[l]+j*KV+off,128)*0.08838834765f;
    if(scores[j]>max)max=scores[j];
   }
   for(int j=0;j<=pos;j++)total+=(scores[j]=expf(scores[j]-max));
   float *dest=out+i*D+h*128;
   for(int d=0;d<128;d++)dest[d]=0;
   for(int j=0;j<=pos;j++){
    float p=scores[j]/total;
    for(int d=0;d<128;d++)dest[d]+=p*v[l][j*KV+off+d];
   }
  }
 }
}
float *run(int start,int len){
 if(start<0||len<1||start+len>N)return 0;
 for(int i=0;i<len;i++)unpack(table[0],ids[i],D,x+i*D);
 for(int l=0;l<36;l++){
  int base=1+l*7;
  rms(x,tmp,l*2,len);
  linear(base,tmp,D,q,D,len);
  linear(base+1,tmp,D,k[l]+start*KV,KV,len);
  linear(base+2,tmp,D,v[l]+start*KV,KV,len);
  attend(l,start,len);
  linear(base+3,out,D,tmp,D,len);
  for(int i=0;i<len*D;i++)x[i]+=tmp[i];
  rms(x,tmp,l*2+1,len);
  linear(base+4,tmp,D,gate,H,len);
  linear(base+5,tmp,D,up,H,len);
  for(int i=0;i<len*H;i++)gate[i]=gate[i]*up[i]/(1+expf(-gate[i]));
  linear(base+6,gate,H,tmp,D,len);
  for(int i=0;i<len*D;i++)x[i]+=tmp[i];
  progress(l+1);
 }
 rms(x+(len-1)*D,tmp,72,1);
 for(int i=0;i<6;i++){unpack(table[0],choices[i],D,scratch);logits[i]=dot(tmp,scratch,D);}
 return logits;
}
