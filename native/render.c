// Redemption Sky renderer: draws one moment of the day into an RGB buffer.
//
// Coordinates live in a scene 2560 units wide whose ground line ends at y = 1080.
// The image is anchored to the ground: taller screens show more sky, wider ones less.
// Struct P must match `Scene` in scene.py, field by field.
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
typedef float F;
typedef struct { F sx,sy,sr,sunA,glowA,wideA; F sunT[3],sunB[3],glow[3];
  F mx,my,mr,moonA,phase,limb; F moonC[3];
  F cover,overcast,mist,drift,streakDrift,seed; F cHi[3],cMid[3],cLo[3],streak[3],fog[3]; F streakA,grain; } P;
static inline F cl(F v){return v<0?0:v>1?1:v;}
static inline F ss(F a,F b,F v){v=cl((v-a)/(b-a));return v*v*(3-2*v);}
static inline F mx(F a,F b,F t){return a+(b-a)*t;}
static inline F h2(int x,int y){uint32_t n=x*374761393u+y*668265263u;n=(n^(n>>13))*1274126177u;return ((n^(n>>16))&0xffff)/65535.f;}
static F vn(F x,F y){int i=floorf(x),j=floorf(y);x-=i;y-=j;x=x*x*x*(x*(x*6-15)+10);y=y*y*y*(y*(y*6-15)+10);
  return mx(mx(h2(i,j),h2(i+1,j),x),mx(h2(i,j+1),h2(i+1,j+1),x),y);}
static F fbm(F x,F y,int o){F s=0,a=.5,t=0;while(o--){s+=a*vn(x,y);t+=a;a*=.5;x=x*2.03f+17.1f;y=y*2.03f+9.7f;}return s/t;}
static inline void mix3(F*c,const F*d,F t){for(int k=0;k<3;k++)c[k]+=(d[k]-c[k])*t;}
static F seg(F x,F y,F x0,F y0,F x1,F y1,F r){F dx=x1-x0,dy=y1-y0,t=cl(((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy));return hypotf(x-x0-t*dx,y-y0-t*dy)-r;}
static F cactus(F x,F y){F d=seg(x,y,2316.5f,943,2316.5f,1046,6.6f);
  static const F q[][5]={{2292,955,2292,984,4.6f},{2292,984,2295.5f,994,4.6f},{2295.5f,994,2304,1000,4.6f},{2304,1000,2316,1001,4.6f},
    {2341,942,2341,972,4.6f},{2341,972,2337.5f,982,4.6f},{2337.5f,982,2329,987,4.6f},{2329,987,2316,988,4.6f}};
  for(int i=0;i<8;i++)d=fminf(d,seg(x,y,q[i][0],q[i][1],q[i][2],q[i][3],q[i][4]));return d;}
// streaks: x centre, y, half length, half thickness, taper side (-1 left, 0 both, 1 right), minimum cover
static const F ST[][6]={{1915,647,62,2.2f,-1,0},{1735,706,168,3.6f,1,0},{1950,744,240,3.6f,1,0},
 {640,700,210,3.4f,1,.02f},{880,744,150,2.8f,-1,.02f},{470,652,90,2.4f,0,.02f},{2380,690,130,2.8f,0,.1f},{1240,610,190,3,1,.1f},{250,560,230,3.4f,-1,.12f}};
void render(int w,int h,const F*lut,const F*ridge,const F*lay,const F*stars,int ns,const P*p,uint8_t*out){
  F s=2560.f/w,y0=1080-h*s; F*st=calloc((size_t)w*h*3,sizeof(F));
  for(int i=0;i<ns;i++){const F*q=stars+6*i;F cx=q[0]/s,cy=(q[1]-y0)/s,r=fmaxf(q[2]/s,.55f);int R=ceilf(r*4);
    for(int y=(int)cy-R;y<=(int)cy+R;y++)for(int x=(int)cx-R;x<=(int)cx+R;x++)if(x>=0&&y>=0&&x<w&&y<h){
      F d=hypotf(x+.5f-cx,y+.5f-cy)/r,a=expf(-d*d*1.1f)+.05f*expf(-d*.9f);for(int k=0;k<3;k++)st[3*(y*w+x)+k]+=a*q[3+k];}}
  #pragma omp parallel for schedule(dynamic,8)
  for(int j=0;j<h;j++)for(int i=0;i<w;i++){
    F x=(i+.5f)*s,y=y0+(j+.5f)*s,c[3]={0,0,0}; 
    F gr=(h2(i*7+1,j*3+5)-.5f)*.55f+(vn(x/2.6f,y/2.6f)-.5f)*.8f+(fbm(x/190,y/150,3)-.5f)*1.1f;
    int col=(int)fminf(x,2559); const F*g=ridge;
    F top=g[col]; 
    if(y<top+1.5f*s){
      F v=fmaxf(fminf(y,1079),0)/1079*1023;int a=v;F f=v-a;int b2=a<1023?a+1:a;for(int k=0;k<3;k++)c[k]=mx(lut[3*a+k],lut[3*b2+k],f);
      F lum=.3f*c[0]+.6f*c[1]+.1f*c[2]; F vis=1-ss(.13f,.27f,lum);
      F dxs=x-p->sx,dys=y-p->sy,d=sqrtf(dxs*dxs+dys*dys);
      F dm=hypotf(x-p->mx,y-p->my);
      F md=ss(p->mr+.8f*s,p->mr-.8f*s,dm);
      for(int k=0;k<3;k++)c[k]+=st[3*(j*w+i)+k]*vis*(1-p->overcast)*(1-ss(620,860,y))*(1-md);
      F e=fmaxf(d-p->sr,0);
      mix3(c,p->glow,p->glowA*.80f*expf(-e/75));
      { F dd=sqrtf(dxs*dxs*.35f+dys*dys*1.3f); mix3(c,p->glow,p->wideA*expf(-dd*dd/(620.f*620.f))); }
      F sd=ss(p->sr+.8f*s,p->sr-.8f*s,d)*p->sunA; F t=cl((dys/p->sr+1)*.5f),sc[3];for(int k=0;k<3;k++)sc[k]=mx(p->sunT[k],p->sunB[k],t); mix3(c,sc,sd);
      if(p->moonA>0){ // phase: lit fraction 0..1, limb: direction of the lit side
        F ax=cosf(p->limb),ay=sinf(p->limb),u=((x-p->mx)*ax+(y-p->my)*ay)/p->mr,vv=(-(x-p->mx)*ay+(y-p->my)*ax)/p->mr;
        F edge=(1-2*p->phase)*sqrtf(fmaxf(1-vv*vv,0)),lit=ss(-.03f,.03f,u-edge);
        F mc[3]={p->moonC[0],p->moonC[1],p->moonC[2]};
        F mare=ss(.5f,.56f,fbm((x-p->mx)/p->mr*1.9f+21.4f,(y-p->my)/p->mr*1.9f+63.2f,3)); for(int k=0;k<3;k++)mc[k]*=1-.08f*mare;
        F dark[3]={c[0]*.8f+.035f,c[1]*.8f+.02f,c[2]*.8f+.045f};
        mix3(dark,mc,lit); mix3(c,p->moonC,.20f*p->moonA*p->phase*expf(-fmaxf(dm-p->mr,0)/70)*(1-md)); mix3(c,dark,md*p->moonA);
      }
      // flat streaks
      for(int q=0;q<9;q++){ const F*z=ST[q]; F dy=fabsf(y-z[1]); if(dy>z[3]+3)continue; F X=x-z[0]-p->streakDrift*(.6f+.1f*q); X=fmodf(X+1280+2560*8,2560)-1280;
        F uu=X/z[2]; if(fabsf(uu)>=1)continue; F th=1.3f*z[3]*(z[4]>0?powf(cl((1-uu)*.5f),.7f)*sqrtf(cl((1+uu)*3.2f)):z[4]<0?powf(cl((1+uu)*.5f),.7f)*sqrtf(cl((1-uu)*3.2f)):sqrtf(1-uu*uu));
        F al=ss(th+.7f*s,th-.7f*s,dy)*p->streakA*ss(z[5]-.01f,z[5]+.03f,p->cover+.011f); 
        mix3(c,p->streak,al*(.35f+.65f*fmaxf(sd,.45f))*(1-ss(150,70,dm)*fminf(p->moonA,1))); }
      // flat clouds, seen in perspective
      if(p->cover>.05f){ F el=fmaxf(960-y,6),z=900/(el+260); F U=(x-1280)*z/1000-p->drift*.0027f+p->seed,V=z*5.2f;
        #define CL(u,v) (fbm((u)*1.05f,(v),3)*.66f+fbm((u)*.45f+5,(v)*.55f+3,2)*.34f)
        F n=CL(U,V),nu=CL(U+.02f,V-.22f); F thr=mx(.68f,.42f,p->cover);
        F a=ss(thr,thr+.012f,n),in=n-thr; F body=ss(.03f,.12f,in)*.75f+ss(-.02f,.10f,nu-thr)*.25f;
        F cc[3]={p->cHi[0],p->cHi[1],p->cHi[2]}; mix3(cc,p->cMid,body*.42f);
        a*=(.50f+.32f*ss(0,.05f,in))*(1-.6f*ss(720,890,y)); mix3(c,cc,a*(1-p->overcast)); }
      // overcast: soft violet and rose banks
      if(p->overcast>0){ F yy=y/880, b=fbm((x-p->drift*2)/900+p->seed,y/120+2,4),b3=fbm((x-p->drift*3)/520+9,y/70,3); F oc[3];
        for(int k=0;k<3;k++)oc[k]=mx(p->cMid[k],p->cHi[k],ss(.05f,1,yy)); mix3(oc,p->cLo,.55f*ss(.44f,.64f,b)*(1-.6f*yy)); mix3(oc,p->cHi,.40f*ss(.52f,.68f,b3)*yy);
        F thru=.45f*sd*(1-ss(.4f,.7f,b)); mix3(oc,sc,thru); mix3(c,oc,p->overcast*.94f); }
      if(p->mist>0)mix3(c,p->fog,p->mist*.75f*ss(560,900,y));
    }
    for(int q=0;q<5;q++){ F t0=g[q*2560+col]; F a=ss(t0-.7f*s,t0+.7f*s,y); if(q==4){F ca=ss(.7f*s,-.7f*s,cactus(x,y)); if(ca>0){F C[3]={lay[24],lay[25],lay[26]};if(p->mist>0)mix3(C,p->fog,p->mist*.22f);mix3(c,C,ca);}} if(a<=0)continue; F L[3]; F dp=cl((y-t0)/90);
      for(int k=0;k<3;k++)L[k]=mx(lay[q*6+k],lay[q*6+3+k],dp);
      if(p->mist>0){F fb=fbm((x-p->drift*4)/420+q*7,y/60+q*3,3); mix3(L,p->fog,cl(p->mist*(1-.19f*q)*(.42f+.50f*ss(0,1,dp)+.45f*(fb-.5f))));}
      mix3(c,L,a);
    }
    F m=1+gr*p->grain,di=(h2(i+91,j+17)-.5f)*1.2f; uint8_t*o=out+3*(j*w+i);
    for(int k=0;k<3;k++){F v=c[k]*m*255+di;o[k]=v<0?0:v>255?255:(uint8_t)(v+.5f);}
  } free(st);}
