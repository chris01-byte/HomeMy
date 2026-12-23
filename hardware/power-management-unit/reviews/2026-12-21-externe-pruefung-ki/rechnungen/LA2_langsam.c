/* LA2: langsame Schaltvorgänge mit Erwärmung. modus 0: Hauptschalter Q1..Q3 auf den Systembus, 1: Motion-Gate Q7/Q8 auf den Motion-Bus. Voll implizit (Newton, 2 Unbekannte), Foster-Netz, Tabellen aus LA2_langsam.py */
#include <math.h>
#include <string.h>
#include <stdlib.h>
#define NV 2401
#define NT 4
typedef struct { int nfo,nsoa,nlv; const double *I,*G,*Crss,*r,*tau,*soa,*lt,*Cm; double TG[NT],lv0,dlv,Ciss; } Tab;
static double kan(const Tab*q,double vgs,double vds,double T,double kron,double*gm,double*gd){ double x=vgs/.005; if(x<0)x=0; if(x>NV-2)x=NV-2; int i=(int)x; double f=x-i; int j=0; while(j<NT-2&&T>q->TG[j+1])j++; double h=(T-q->TG[j])/(q->TG[j+1]-q->TG[j]); if(h<0)h=0; if(h>1.6)h=1.6; const double*A=q->I+j*NV,*B=A+NV; double a=A[i]*(1-h)+B[i]*h,b=A[i+1]*(1-h)+B[i+1]*h; double Is=a+(b-a)*f, g1=(b-a)/.005; double G=(q->G[i]*(1-f)+q->G[i+1]*f)/kron; if(Is<1e-9){Is=1e-9;} double y=G*vds/Is; if(y>30)y=30; if(y<-30)y=-30; double t=tanh(y); *gm=g1*(t-y*(1-t*t)); *gd=G*(1-t*t)+1e-9; return Is*t; }
static double crss(const Tab*q,double v){ if(v<0)return q->Crss[0]; double x=v*10; if(x>798)x=798; int i=(int)x; return q->Crss[i]+(q->Crss[i+1]-q->Crss[i])*(x-i); }
/* p: 0 modus,1 U0,2 Rq,3 Ihg bzw. VBST,4 R34,5 C400(Cg),6 R400,7 CK bzw. Cb,8 RK,9 Rlast,10 Ilast,11 Vlast,12 dv1,13 dv2,14 dv3,15 Tc,16 kiss,17 kgd,18 Iscp,19 tscp,20 Iab,21 takt,22 phase,23 tau_imon,24 verzug,25 offset,26 tend,27 dt,28 Cm(Zahl*k),29 Vg0,30 tab_t (Zeitgrenze),31 Vmin an der Zeitgrenze,32 gleak,33 nfet,34 kron,35 Vab: Abbruch nur unter dieser Busspannung, 36 dIab Schwelle Abfall */
int la2_slow(const Tab*q,int N,int np,const double*PP,double*O,int ntr,double*tr){
 int nz=60000; double*Pz=malloc(sizeof(double)*nz),*Vz=malloc(sizeof(double)*nz),*E=malloc(sizeof(double)*(nz+1)),*Q=malloc(sizeof(double)*(nz+1)); double tz=1e-5;
 for(int c=0;c<N;c++){ const double*p=PP+c*np; double*o=O+c*12; int mo=(int)p[0]; double dt=p[27]; int n=(int)(p[26]/dt); double Vg=p[29],Vs=0,Vk=0,Vc=0,I=0; double X[3][24]; memset(X,0,sizeof(X)); double ab[24]; for(int i=0;i<q->nfo;i++) ab[i]=1-exp(-dt/q->tau[i]); int nf=(int)p[33]; double Tj[3]={p[15],p[15],p[15]}; double Imax=0,Pmax=0,Em[3]={0,0,0},Tm=p[15]; int aus=0; double tl=0,taus=-1,Iaus=0,im=0,na=p[22]*p[21],tv=1e9; int gr=0; memset(Pz,0,sizeof(double)*nz); memset(Vz,0,sizeof(double)*nz); int kmax=0; double Vdo=p[1]-(mo?p[2]:0); double nend=n;
  int ts=n/(ntr>0?ntr:1); if(ts<1)ts=1; int it_=0;
  for(int k=0;k<n;k++){ double t=k*dt; double Vd=Vdo; double cgs=(mo?4:nf)*p[16]*q->Ciss; double vg=Vg,vs=Vs,Is=0,Ii[3]={0,0,0}; int ok=0;
   double cs=0; if(!mo){ double x=Vs<0?0:(Vs>59?59:Vs); int i=(int)x; cs=p[28]*(q->Cm[i]+(q->Cm[i+1]-q->Cm[i])*(x-i)); } double gk=mo?0:(p[7]>0?1/(p[8]+dt/p[7]):0); double kc=p[6]>0?1/(p[6]+dt/(p[5]>0?p[5]:1e-15)):0;
   for(int it=0;it<60;it++){ Is=0; double GM=0,GD=0; for(int j=0;j<nf;j++){ double a,b; Ii[j]=kan(q,vg-vs-p[12+j],Vd-vs,Tj[j],p[34],&a,&b); Is+=Ii[j]; GM+=a; GD+=b; }
     double cgd=(mo?2:nf)*p[17]*crss(q,.5*((Vd-vg)+(Vdo-Vg)))+(mo?2*1.5e-9:0); double ig,gg,gs=0; double u=vg-vs; if(aus){ double R=mo?30.:30.; ig=-u/R; gg=1/R; if(!mo&&u/R>.2){ig=-.2;gg=0;} gs=-gg; } else if(mo){ ig=(p[3]+vs-vg)/p[4]; gg=1/p[4]; gs=-gg; ig-=p[32]*vg; gg+=p[32]; } else { ig=u<11.1?p[3]:0; gg=0; }
     double F1=cgs*((vg-vs)-(Vg-Vs))/dt+cgd*((vg-Vd)-(Vg-Vdo))/dt-ig, a11=cgs/dt+cgd/dt+gg, a12=-cgs/dt+gs; if(mo){ F1+=kc*(vg-Vc); a11+=kc; } else { F1+=p[5]*(vg-Vg)/dt; a11+=p[5]/dt; }
     double Cl=mo?p[7]:cs; double IL=(vs>p[11]?p[10]:0); double F2=-cgs*((vg-vs)-(Vg-Vs))/dt+Cl*(vs-Vs)/dt+vs/p[9]+gk*(vs-Vk)+IL-Is, a21=-cgs/dt-GM, a22=cgs/dt+Cl/dt+1/p[9]+gk+GM+GD; double a13=-cgd/dt, a23=-GD; double F3=(Vd-p[1])/p[2]+(mo?1.:0.)+Is-cgd*((vg-Vd)-(Vg-Vdo))/dt; double a31=GM-cgd/dt,a32=-GM-GD,a33=1/p[2]+GD+cgd/dt; { double q3=1/a33; F1-=a13*q3*F3; a11-=a13*q3*a31; a12-=a13*q3*a32; F2-=a23*q3*F3; a21-=a23*q3*a31; a22-=a23*q3*a32; }
     double det=a11*a22-a12*a21, dg=(F1*a22-a12*F2)/det, ds=(a11*F2-a21*F1)/det; double dd=(F3-a31*dg-a32*ds)/a33; double L=it<15?.25:(it<30?.02:(it<45?.002:2e-4)); if(fabs(dd)>L)dd=dd>0?L:-L; Vd-=dd; if(fabs(dg)>L)dg=dg>0?L:-L; if(fabs(ds)>L)ds=ds>0?L:-L; vg-=dg; vs-=ds; if(fabs(dg)<1e-7&&fabs(ds)<1e-7&&fabs(dd)<1e-7){ok=1;break;} if(it==59&&fabs(dg)<1e-4&&fabs(ds)<1e-4&&fabs(dd)<1e-4)ok=1; }
   if(!ok) o[11]+=1;
   if(mo) Vc+=kc*(vg-Vc)*dt/(p[5]>0?p[5]:1e-15); else if(p[7]>0) Vk+=gk*(vs-Vk)*dt/p[7];
   Vg=vg;Vs=vs;I=Is;Vdo=Vd; if(Is>Imax)Imax=Is; double pm=0; for(int j=0;j<nf;j++){ double P=Ii[j]*(Vd-Vs); Em[j]+=P*dt; if(P>pm)pm=P; double T=p[15]; for(int i=0;i<q->nfo;i++){ X[j][i]+=ab[i]*(P-X[j][i]); T+=q->r[i]*X[j][i]; } Tj[j]=T; if(T>Tm)Tm=T; } if(pm>Pmax)Pmax=pm;
   int kz=(int)(t/tz); if(kz<nz){ Pz[kz]+=pm*dt/tz; Vz[kz]+=(Vd-Vs)*dt/tz; kmax=kz+1; }
   im+=(Is-im)*dt/p[23]; if(!aus){ tl=Is>p[18]?tl+dt:0; if(tl>p[19]){aus=1;gr=1;taus=t;Iaus=Is;} if(mo&&p[20]>0&&t>=na){ na+=p[21]; if(im+p[25]>p[20]&&tv>1e8&&Vs<p[35]) tv=t+p[24]; } if(t>=tv&&!aus){aus=1;gr=2;taus=t;Iaus=Is;} if(p[30]>0&&t>=p[30]&&Vs<p[31]&&!aus){aus=1;gr=3;taus=t;Iaus=Is;} }
   if(ntr>0&&k%ts==0&&it_<ntr){ double*w=tr+(size_t)(c*ntr+it_)*6; w[0]=t;w[1]=Vg;w[2]=Vs;w[3]=Is;w[4]=Tj[0];w[5]=pm; it_++; }
   if((aus&&Vg-Vs<1.5&&t>taus+2e-4)||(!aus&&Vd-Vs<.02*(1+I)&&Vg-Vs>6)) { nend=k; break; } }
  /* SOA */
  E[0]=Q[0]=0; for(int i=0;i<kmax;i++){ E[i+1]=E[i]+Pz[i]*tz; Q[i+1]=Q[i]+Pz[i]*Vz[i]*tz; } double best=0,bw=0; for(double w=tz;w<=1.0;w*=1.45){ int m=(int)(w/tz+.5); if(m>kmax)break; double em=0; int b=0; for(int i=0;i+m<=kmax;i++) if(E[i+m]-E[i]>em){em=E[i+m]-E[i];b=i;} if(em<=0)continue; double vm=(Q[b+m]-Q[b])/em; double lv=(log(vm<.7?.7:vm)-q->lv0)/q->dlv; if(lv<0)lv=0; if(lv>q->nlv-2)lv=q->nlv-2; int iv=(int)lv; double fv=lv-iv; double l=log(m*tz); int j=0; while(j<q->nsoa-2&&l>q->lt[j+1])j++; double h=(l-q->lt[j])/(q->lt[j+1]-q->lt[j]); if(h<0)h=0; if(h>1)h=1; const double*A=q->soa+j*q->nlv,*B=A+q->nlv; double li=(A[iv]*(1-fv)+A[iv+1]*fv)*(1-h)+(B[iv]*(1-fv)+B[iv+1]*fv)*h; double u=em/(m*tz)/(vm*exp(li))*150/(175-p[15]); if(u>best){best=u;bw=m*tz;} }
  double em=Em[0]>Em[1]?Em[0]:Em[1]; if(Em[2]>em)em=Em[2]; o[0]=Imax;o[1]=Pmax;o[2]=em;o[3]=Tm;o[4]=best;o[5]=bw;o[6]=taus;o[7]=gr;o[8]=Vs;o[9]=Iaus;o[10]=nend*dt; }
 free(Pz);free(Vz);free(E);free(Q); return 0; }
