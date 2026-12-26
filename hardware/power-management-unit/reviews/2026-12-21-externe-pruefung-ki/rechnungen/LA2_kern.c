/* LA2: eigener Zeitschrittlöser für den Leistungsteil (Knotenspannungen, BDF2 mit veränderlicher dyadischer Schrittweite, Newton, dichte LU).
   Allgemeines Netz: R, C, spannungsabhängige C (Ladungstabellen), eine Gruppe beliebig gekoppelter Zweige mit L (hohe Frequenz), dL (Zusatz bei tiefer
   Frequenz, Eckkreisfrequenz wc) und R, MOSFET (Kanal, Ciss/Coss/Crss aus den Datenblattkurven, Bodydiode, Durchbruch), Dioden/TVS, zeitgesteuerte
   Schalter, Lasten, eFuse, Treiber und Schutzlogik von U1 und U2, Messreihen (Fühlleitungen).
   Knoten 0..n-1, -1 = Bezug (J2). Alle Einheiten SI. Kein Programmteil aus den Lösern anderer Prüfer. */
#include <math.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#define NX 96
#define MX 56
#define NTB 2601
#define VT0 (-20.0)
#define DVT 0.05
typedef struct {
 int n,m,nR,nC,nK,nF,nZ,nS,nI,nV,nE,nP,nU,np;                          /* Anzahl: Knoten, Zweige, Widerstände, C, nichtlineare C, FET, Dioden, Schalter, Lasten, Quellen, eFuses, Messreihen, Fühlzeilen, Pole */
 int idc,maxschritt,ndump,ncol;
 double tend,hmin,hmax,tolv,tolg,wc,tstart;
 const int *Ra,*Rb; const double *Rg;
 const int *Ca,*Cb; const double *Cc;
 const int *La,*Lb; const double *L,*dL,*LR;
 const int *Ka,*Kb,*Kt; const double *Ks;                              /* Tabelle, Faktor */
 const double *KQ,*KC; int nKT;                                        /* Tabellen Q(V), C(V): nKT x NTB */
 const int *Fd,*Fg,*Fs,*Ft; const double *Fp;                          /* je FET 8 Werte: m, kgm, dvt, kron, kgs, kgd, kds, vav */
 const double *FI,*FG,*FQd,*FCd,*FQs,*FCs,*FCg;                        /* je Typ: Isat(vgs), Gon(vgs), Qgd(vdg), Cgd, Qds, Cds: NTB Punkte; Cgs */
 const int *Za,*Zb,*Zt; const double *Zp;                              /* 0 TVS zweiseitig: vbr,rd,n ; 1 Diode a->b: v0,rs,n,vbr,rbr */
 const int *Sa,*Sb; const double *Sp;                                  /* g_ein,g_aus,t_ein,t_aus,tau */
 const int *Ia,*Ib; const double *Ip;                                  /* I, P, vmin, tAus */
 const int *Va,*Vb; const double *Vp;                                  /* Spannung, Leitwert */
 const int *Ea,*Eb; const double *Ep;                                  /* je eFuse 16 Werte */
 const int *Pn; const double *Pc,*Pp;                                  /* Messreihe: 4 Knoten, 4 Faktoren; Pp: Fühlzeile1,f1,Fühlzeile2,f2,konst,tau,lo,hi */
 const double *UL,*Ud,*UR;                                             /* Fühlzeilen nU x m */
 const double *A0,*AL,*AR,*pol;                                        /* A-C-Strecke: je Zweig; AR m x np */
 const double *U1,*U2;                                                 /* Parameter der Bausteine */
 const int *U1k,*U2k;
} Netz;
typedef struct { double *pmin,*pmax,*tmin,*tmax,*tlo,*thi,*s33p,*s33n,*s100p,*s100n,*nmin,*nmax,*n33,*n100; double *zI,*zE,*zIm; double *fV,*fE,*fIav,*fEav,*fI; double *eo; double *u1,*u2; double *vend,*iend; double *spur; int nsp; int schritte,verworfen,newton,fehler; double iLmax[MX],iLmin[MX]; } Aus;
static inline double sp(double x,double n,double*d){ double y=x/n; if(y>35){*d=1;return x;} if(y<-35){*d=0;return 0;} double e=exp(y); *d=e/(1+e); return n*log1p(e); }
static inline double tab(const double*t,double v,double*d){ double x=(v-VT0)/DVT; if(x<=0){*d=(t[1]-t[0])/DVT;return t[0]+*d*(v-VT0);} int i=(int)x; if(i>=NTB-1){*d=(t[NTB-1]-t[NTB-2])/DVT;return t[NTB-1]+*d*(v-VT0-(NTB-1)*DVT);} *d=(t[i+1]-t[i])/DVT; return t[i]+(t[i+1]-t[i])*(x-i); }
static int lu(double*A,int n,int*piv){ for(int k=0;k<n;k++){ int p=k; double b=fabs(A[k*n+k]); for(int i=k+1;i<n;i++){double c=fabs(A[i*n+k]); if(c>b*1.0001){b=c;p=i;}} piv[k]=p; if(b<1e-300) return k+1; if(p!=k) for(int j=0;j<n;j++){double t=A[k*n+j];A[k*n+j]=A[p*n+j];A[p*n+j]=t;} double q=1/A[k*n+k]; double*rk=A+k*n; for(int i=k+1;i<n;i++){ double*ri=A+i*n; double f=ri[k]*q; if(f!=0){ ri[k]=f; for(int j=k+1;j<n;j++) ri[j]-=f*rk[j]; } else ri[k]=0; } } return 0; }
static void lus(const double*A,int n,const int*piv,double*b){ for(int k=0;k<n;k++){ int p=piv[k]; if(p!=k){double t=b[k];b[k]=b[p];b[p]=t;} } for(int i=1;i<n;i++){ double s=b[i]; const double*r=A+i*n; for(int j=0;j<i;j++) s-=r[j]*b[j]; b[i]=s; } for(int i=n-1;i>=0;i--){ double s=b[i]; const double*r=A+i*n; for(int j=i+1;j<n;j++) s-=r[j]*b[j]; b[i]=s/r[i]; } }
static int inv(double*A,int n){ static __thread double B[MX*MX]; int piv[MX]; if(lu(A,n,piv)) return 1; for(int c=0;c<n;c++){ double e[MX]; for(int i=0;i<n;i++) e[i]=0; e[c]=1; /* Zeilentausch wie in lus */ lus(A,n,piv,e); for(int i=0;i<n;i++) B[i*n+c]=e[i]; } memcpy(A,B,sizeof(double)*n*n); return 0; }
typedef struct { int gueltig; double *G,*Y,*YL,*YD; double a,b,c; } Mat;
#define NK_ 26
static double V(const double*v,int k){ return k<0?0:v[k]; }
static void st(double*G,int n,int a,int b,double g){ if(a>=0)G[a*n+a]+=g; if(b>=0)G[b*n+b]+=g; if(a>=0&&b>=0){G[a*n+b]-=g;G[b*n+a]-=g;} }
static void mat_bauen(const Netz*N,Mat*M,double h,double a,double b,double c){ int n=N->n,m=N->m; double w=N->wc; if(!M->G){ M->G=malloc(sizeof(double)*n*n); M->Y=malloc(sizeof(double)*(m*m+1)); M->YL=malloc(sizeof(double)*(m*m+1)); M->YD=malloc(sizeof(double)*(m*m+1)); }
  M->a=a;M->b=b;M->c=c; memset(M->G,0,sizeof(double)*n*n); int dc=h<=0; double kd=dc?0:w*a/(a+w*h), ke=dc?0:w/(a+w*h);
  for(int i=0;i<m*m;i++) M->Y[i]=N->LR[i]+(dc?0:N->L[i]*a/h+N->dL[i]*kd); if(dc) for(int i=0;i<m;i++) M->Y[i*m+i]+=1e-7; inv(M->Y,m);
  if(!dc) for(int i=0;i<m;i++) for(int j=0;j<m;j++){ double s=0,q=0; for(int k=0;k<m;k++){ s+=M->Y[i*m+k]*N->L[k*m+j]; q+=M->Y[i*m+k]*N->dL[k*m+j]; } M->YL[i*m+j]=s/h; M->YD[i*m+j]=q*ke; } else { memset(M->YL,0,sizeof(double)*m*m); memset(M->YD,0,sizeof(double)*m*m); }
  double*G=M->G; for(int i=0;i<n;i++) G[i*n+i]+=1e-9;
  for(int i=0;i<N->nR;i++) st(G,n,N->Ra[i],N->Rb[i],N->Rg[i]);
  for(int i=0;i<N->nV;i++) st(G,n,N->Va[i],N->Vb[i],N->Vp[2*i+1]);
  if(!dc) for(int i=0;i<N->nC;i++) st(G,n,N->Ca[i],N->Cb[i],N->Cc[i]*a/h);
  for(int i=0;i<m;i++) for(int j=0;j<m;j++){ double y=M->Y[i*m+j]; int p=N->La[i],q=N->Lb[i],r=N->La[j],s=N->Lb[j]; if(p>=0&&r>=0)G[p*n+r]+=y; if(p>=0&&s>=0)G[p*n+s]-=y; if(q>=0&&r>=0)G[q*n+r]-=y; if(q>=0&&s>=0)G[q*n+s]+=y; }
  M->gueltig=1; }
/* FET: Ströme in Drain, Gate, Source ohne Kapazitäten */
static inline void kanal(const Netz*N,int f,double vgs,double vds,double*I,double*gm,double*gd,double*Iav){ const double*p=N->Fp+8*f; int t=N->Ft[f]; double d1,d2; double is=tab(N->FI+t*NTB,vgs-p[2],&d1)*p[0]*p[1]; d1*=p[0]*p[1]; double g=tab(N->FG+t*NTB,vgs-p[2],&d2)*p[0]/p[3]; d2*=p[0]/p[3]; if(is<0)is=0; if(g<0)g=0; double i,a,b; if(is<1e-9){ i=0;a=0;b=1e-9; } else { double x=g*vds/is, T=tanh(x), S=1-T*T; i=is*T; b=g*S; a=d1*T+is*S*vds*(d2/is-g*d1/(is*is)); }
  double e; double q=sp(-vds-0.66,0.05,&e); double gb=450*p[0]; i-=gb*q; b+=gb*e; double u=sp(vds-p[7],0.4,&e); double ga=40*p[0]; i+=ga*u; b+=ga*e; *Iav=ga*u; *I=i;*gm=a;*gd=b; }
/* eFuse: Ep: 0 Ron,1 Isat,2 Vd,3 Rd,4 3xIOL,5 tft,6 Iscp,7 tscp,8 tfall,9 Vrev,10 trcb,11 Vov_ein,12 Vov_aus,13 tov,14 tau_ov,15 IOL, 16 tpause, 17 tov_ein; Zustand: 0 ein,1 fällt,2 gesperrt,3 begrenzt */
#define NEP 20
static inline double efi(const double*p,int z,double ilim,double d,double*g){ double i=0,G=0,e; double Is=z==0?p[1]:(z==1||z==3?ilim:0); if(Is>1e-3){ double T=tanh(d/(p[0]*Is)); i=Is*T; G=(1-T*T)/p[0]; } double q=sp(-d-p[2],0.04,&e); i-=q/p[3]; G+=e/p[3]; *g=G; return i; }
/* U1: 0 Vscp,1 tscp,2 tau_iscp,3 Rsh,4 Ihg,5 Rhg,6 Vrev,7 trev,8 modus(1 Entprellung,2 speichert,0 aus),9 kappa,10 Idg,11 Rdg,12 Vfwd,13 tfwd,14 Isrc,15 Vg4,16 Vpor,17 tau_ac,18 toff_erzwungen(HGATE), 19 Lsh
   U1k: 0 HG-Netz,1 A(Common),2 DG-Netz,3 Kanalquelle(S von Q4..6),4 SYS,5 Zweig Shunt,6 Messreihe VS (Nummer),7 Fuehlzeile Shuntzusatz (-1), 8 OUT-Knoten
   U2: 0 Vscp,1 tscp,2 tau,3 Rsh,4 Lsh,5 Ipd,6 Rpd,7 tpd,8 toff_erzwungen,9 modus(1 Entprellung,0 Laufzeit), 10 Verzug nach INP
   U2k: 0 PD-Netz,1 SRC,2 Zweig Shunt,3 Fuehlzeile Shuntzusatz */
int la2_lauf(const Netz*N,double*v,double*il,double*jl,Aus*o){
 int n=N->n,m=N->m; double hm=N->hmin; static __thread Mat cache[NK_][6]; for(int i=0;i<NK_;i++)for(int j=0;j<6;j++){ if(cache[i][j].G){free(cache[i][j].G);free(cache[i][j].Y);free(cache[i][j].YL);free(cache[i][j].YD);} memset(&cache[i][j],0,sizeof(Mat)); }
 double v1[NX],v2[NX],i1[MX],i2[MX],j1[MX],j2[MX],di[MX],sk[MX]; double x[NX]; double J[NX*NX],r[NX],b[NX]; int piv[NX]; double yh[MX];
 double tK[64][2]; double kq1[64],kq2[64]; double fq1[24][3],fq2[24][3]; double *xp=calloc((size_t)(m*(N->np>0?N->np:1)),sizeof(double));
 double ilE[8]={0},tE[8],aE[8],bE[8],cE[8],oE[8],uE[8],wE[8]; int zE[8]; for(int e=0;e<8;e++){zE[e]=0;tE[e]=1e9;aE[e]=bE[e]=cE[e]=oE[e]=wE[e]=0;uE[e]=0;}
 double t=N->tstart; int k=0,kp=-99; int neu=1; int warte=0; o->fehler=0;o->schritte=o->verworfen=o->newton=0;o->nsp=0;
 int dcmod=N->idc; /* 1: nur Gleichstromlösung */
 for(int i=0;i<n;i++){v1[i]=v2[i]=v[i];} for(int i=0;i<m;i++){i1[i]=i2[i]=il[i];j1[i]=j2[i]=jl[i];di[i]=0;sk[i]=0;for(int q=0;q<N->np;q++)xp[i*N->np+q]=il[i];o->iLmax[i]=-1e30;o->iLmin[i]=1e30;}
 double d; for(int i=0;i<N->nK;i++){ double u=V(v,N->Ka[i])-V(v,N->Kb[i]); double s=u<0?-1:1; kq1[i]=kq2[i]=s*tab(N->KQ+N->Kt[i]*NTB,fabs(u),&d)*N->Ks[i]; }
 for(int f=0;f<N->nF;f++){ const double*p=N->Fp+8*f; int ty=N->Ft[f]; double vd=V(v,N->Fd[f]),vg=V(v,N->Fg[f]),vs=V(v,N->Fs[f]); fq1[f][0]=fq2[f][0]=(vg-vs)*N->FCg[ty]*p[0]*p[4]; fq1[f][1]=fq2[f][1]=tab(N->FQd+ty*NTB,vd-vg,&d)*p[0]*p[5]; fq1[f][2]=fq2[f][2]=tab(N->FQs+ty*NTB,vd-vs,&d)*p[0]*p[6]; }
 int nP=N->nP; for(int p=0;p<nP;p++){o->pmin[p]=1e30;o->pmax[p]=-1e30;o->tmin[p]=o->tmax[p]=0;o->tlo[p]=o->thi[p]=0;o->s33p[p]=o->s33n[p]=o->s100p[p]=o->s100n[p]=0;o->nmin[p]=1e30;o->nmax[p]=-1e30;o->n33[p]=o->n100[p]=0;} double tnach=1e9;
 double *pf=calloc(nP+1,sizeof(double)),*pw=calloc(nP+1,sizeof(double)); int RB=4096; double*rt=malloc(sizeof(double)*RB),*rv=malloc(sizeof(double)*RB*(nP+1)); int rn=0; int i33=0,i100=0;
 for(int z=0;z<N->nZ;z++){o->zI[z]=0;o->zE[z]=0;o->zIm[z]=0;} for(int f=0;f<N->nF;f++){o->fV[f]=-1e30;o->fE[f]=0;o->fIav[f]=0;o->fEav[f]=0;o->fI[f]=0;}
 for(int e=0;e<N->nE*8;e++) o->eo[e]=0; for(int e=0;e<N->nE;e++){o->eo[8*e+0]=-1;o->eo[8*e+1]=-1;}
 double *u1o=o->u1,*u2o=o->u2; for(int i=0;i<12;i++)u1o[i]=u2o[i]=0; u1o[0]=u1o[1]=u1o[2]=u1o[4]=-1; u2o[0]=u2o[1]=-1;
 const double*U1=N->U1,*U2=N->U2; const int*K1=N->U1k,*K2=N->U2k; int hgaus=0,dgaus=0,pdaus=0; double t1=1e9,t2=1e9,tr=1e9,tx1=-1,tx2=-1,c1=0,c2=0,cr=0,tfw=0; double f1=0,f2=0,fac=0; int acinit=0; double tpd0=1e9,tpr=0,tdg=0; int dgein=0;
 if(N->nU>0||1){ if(K1[5]>=0) f1=U1[3]*il[K1[5]]; if(K2[2]>=0) f2=U2[3]*il[K2[2]]; }
 if(U2[8]>=0){t2=U2[8];} if(U1[18]>=0){t1=U1[18];}
 double tdump=N->tstart; double Iold[64]; for(int i=0;i<N->nI;i++) Iold[i]=0;
 while(1){
  if(!dcmod&&t>=N->tend-1e-15) break; if(o->schritte>=N->maxschritt){o->fehler=2;break;}
  /* nächster fester Zeitpunkt */
  double h=0; Mat*M; double al=1,be=1,ga=0;
  if(!dcmod){ double tn=N->tend; for(int s=0;s<N->nS;s++){ double a=N->Sp[5*s+2],c=N->Sp[5*s+3]; if(a>t+0.2*hm&&a<tn)tn=a; if(c>t+0.2*hm&&c<tn)tn=c; } if(t1>t+0.2*hm&&t1<tn)tn=t1; if(t2>t+0.2*hm&&t2<tn)tn=t2; if(tr>t+0.2*hm&&tr<tn)tn=tr; for(int i=0;i<N->nI;i++){double a=N->Ip[4*i+3]; if(a>t+0.2*hm&&a<tn)tn=a;}
   while(k>0&&t+ldexp(hm,k)>tn+0.3*hm) k--; h=ldexp(hm,k);
   int q; if(neu||kp<-50){ q=5; al=1;be=1;ga=0; } else { int s=k-kp; if(s>1||s<-3){q=5;al=1;be=1;ga=0;} else { q=s+3; double R=ldexp(1.0,s); al=(1+2*R)/(1+R); be=1+R; ga=R*R/(1+R); } }
   M=&cache[k][q]; if(!M->gueltig) mat_bauen(N,M,h,al,be,ga);
  } else { M=&cache[0][5]; if(!M->gueltig) mat_bauen(N,M,-1,1,1,0); }
  double tt=t+h, ih=dcmod?0:1/h;
  /* rechte Seite */
  for(int i=0;i<n;i++) b[i]=0;
  if(!dcmod){ for(int i=0;i<N->nC;i++){ int a=N->Ca[i],c=N->Cb[i]; double q=N->Cc[i]*ih*(be*(V(v1,a)-V(v1,c))-ga*(V(v2,a)-V(v2,c))); if(a>=0)b[a]+=q; if(c>=0)b[c]-=q; }
   double e1[MX],e2[MX]; for(int i=0;i<m;i++){ e1[i]=be*i1[i]-ga*i2[i]; e2[i]=be*j1[i]-ga*j2[i]; } for(int i=0;i<m;i++){ double s=0; const double*p=M->YL+i*m,*q=M->YD+i*m; for(int j=0;j<m;j++) s+=p[j]*e1[j]+q[j]*e2[j]; yh[i]=s; int a=N->La[i],c=N->Lb[i]; if(a>=0)b[a]-=s; if(c>=0)b[c]+=s; } }
  else for(int i=0;i<m;i++) yh[i]=0;
  for(int i=0;i<N->nV;i++){ double q=N->Vp[2*i]*N->Vp[2*i+1]; if(N->Va[i]>=0)b[N->Va[i]]+=q; if(N->Vb[i]>=0)b[N->Vb[i]]-=q; }
  for(int i=0;i<N->nI;i++){ const double*p=N->Ip+4*i; double u=V(v1,N->Ia[i])-V(v1,N->Ib[i]); double q=p[0]; if(p[0]>0){double f=u/3; if(f<0)f=0; if(f>1)f=1; q*=f;} q+=p[1]/(u>p[2]?u:1e30); if(p[1]>0&&u<=p[2]&&u>0) q+=0; if(tt>p[3]) q=0; if(N->Ia[i]>=0)b[N->Ia[i]]-=q; if(N->Ib[i]>=0)b[N->Ib[i]]+=q; }
  /* Schätzwert */
  double R=dcmod||kp<-50||neu?0:h/ldexp(hm,kp); for(int i=0;i<n;i++) x[i]=v1[i]+R*(v1[i]-v2[i]); double xs[NX]; memcpy(xs,x,sizeof(double)*n);
  double gS[32]; for(int s=0;s<N->nS;s++){ const double*p=N->Sp+5*s; double g=p[1]; if(p[2]>=0&&tt>p[2]){ double f=1-exp(-(tt-p[2])/p[4]); g=exp(log(p[1])+(log(p[0])-log(p[1]))*(f>0.999?1:f)); if(p[3]>=0&&tt>p[3]){ double f2_=1-exp(-(tt-p[3])/p[4]); g=exp(log(p[0])+(log(p[1])-log(p[0]))*(f2_>0.999?1:f2_)); } } gS[s]=g; }
  for(int e=0;e<N->nE;e++) if(zE[e]==1){ double f=1-(tt-tE[e])/N->Ep[NEP*e+8]; ilE[e]=f>0?aE[e]*f:0; }
  int ok=0; double kqn[64],fqn[24][3];
  int itmax=dcmod?400:22; double lim=dcmod?2.0:1e9;
  for(int it=0;it<itmax;it++){ o->newton++;
   memcpy(J,M->G,sizeof(double)*n*n); for(int i=0;i<n;i++){ double s=-b[i]; const double*g=M->G+i*n; for(int j=0;j<n;j++) s+=g[j]*x[j]; r[i]=s; }
   #define ADD(a,c,I,G) { if((a)>=0){r[a]+=(I);J[(a)*n+(a)]+=(G); if((c)>=0)J[(a)*n+(c)]-=(G);} if((c)>=0){r[c]-=(I);J[(c)*n+(c)]+=(G); if((a)>=0)J[(c)*n+(a)]-=(G);} }
   if(!dcmod) for(int i=0;i<N->nK;i++){ int a=N->Ka[i],c=N->Kb[i]; double u=V(x,a)-V(x,c),s=u<0?-1:1,dc,dd; double Q=s*tab(N->KQ+N->Kt[i]*NTB,fabs(u),&dc)*N->Ks[i]; dc*=N->Ks[i]; (void)dd; kqn[i]=Q; double I=(al*Q-be*kq1[i]+ga*kq2[i])*ih,G=al*dc*ih; ADD(a,c,I,G); }
   for(int s=0;s<N->nS;s++){ double u=V(x,N->Sa[s])-V(x,N->Sb[s]); ADD(N->Sa[s],N->Sb[s],gS[s]*u,gS[s]); }
   for(int z=0;z<N->nZ;z++){ int a=N->Za[z],c=N->Zb[z]; const double*p=N->Zp+5*z; double u=V(x,a)-V(x,c),I,G,e; if(N->Zt[z]==0){ double s=u<0?-1:1; double q=sp(fabs(u)-p[0],p[2],&e); I=s*q/p[1]; G=e/p[1]; } else { double q=sp(u-p[0],p[2],&e); I=q/p[1]; G=e/p[1]; if(p[3]>0){ q=sp(-u-p[3],0.15,&e); I-=q/p[4]; G+=e/p[4]; } } G+=1e-9; I+=1e-9*u; ADD(a,c,I,G); }
   for(int f=0;f<N->nF;f++){ int D=N->Fd[f],Gk=N->Fg[f],S=N->Fs[f],ty=N->Ft[f]; const double*p=N->Fp+8*f; double vd=V(x,D),vg=V(x,Gk),vs=V(x,S),I,gm,gd,ia; kanal(N,f,vg-vs,vd-vs,&I,&gm,&gd,&ia); if(D>=0){r[D]+=I;J[D*n+D]+=gd; if(Gk>=0)J[D*n+Gk]+=gm; if(S>=0)J[D*n+S]-=gm+gd;} if(S>=0){r[S]-=I;J[S*n+S]+=gm+gd; if(D>=0)J[S*n+D]-=gd; if(Gk>=0)J[S*n+Gk]-=gm;}
    if(!dcmod){ double c0=N->FCg[ty]*p[0]*p[4],Q=(vg-vs)*c0; fqn[f][0]=Q; double Ic=(al*Q-be*fq1[f][0]+ga*fq2[f][0])*ih; ADD(Gk,S,Ic,al*c0*ih); double dc; Q=tab(N->FQd+ty*NTB,vd-vg,&dc)*p[0]*p[5]; dc*=p[0]*p[5]; fqn[f][1]=Q; Ic=(al*Q-be*fq1[f][1]+ga*fq2[f][1])*ih; ADD(D,Gk,Ic,al*dc*ih); Q=tab(N->FQs+ty*NTB,vd-vs,&dc)*p[0]*p[6]; dc*=p[0]*p[6]; fqn[f][2]=Q; Ic=(al*Q-be*fq1[f][2]+ga*fq2[f][2])*ih; ADD(D,S,Ic,al*dc*ih); } }
   for(int e=0;e<N->nE;e++){ int a=N->Ea[e],c=N->Eb[e]; double G,I=efi(N->Ep+NEP*e,zE[e],ilE[e],V(x,a)-V(x,c),&G); G+=1e-9; ADD(a,c,I,G); }
   /* Treiber U2: PD */
   if(pdaus&&K2[0]>=0){ int a=K2[0],c=K2[1]; double u=V(x,a)-V(x,c),f=(tt-t2)/U2[7]; if(f>1)f=1; if(f<0)f=0; double Is=U2[5]*f+1e-6,T=tanh(u/(U2[6]*U2[5])); double I=Is*T,G=Is*(1-T*T)/(U2[6]*U2[5]); ADD(a,c,I,G); }
   if(hgaus&&K1[0]>=0){ int a=K1[0],c=K1[8]; double q=(tt-t1)/20e-9; if(q>1)q=1; if(q<0)q=0; double u=V(x,a)-V(x,c),T=tanh(u/(U1[4]*U1[5])); double I=q*U1[4]*T,G=q*(1-T*T)/U1[5]; ADD(a,c,I,G); }
   if(dgaus&&K1[2]>=0){ int a=K1[2],c=K1[1]; double q=(tt-tdg)/20e-9; if(q>1)q=1; if(q<0)q=0; double u=V(x,a)-V(x,c),T=tanh(u/(U1[10]*U1[11])); double I=q*U1[10]*T,G=q*(1-T*T)/U1[11]; ADD(a,c,I,G); }
   if(dgein&&K1[2]>=0){ int a=K1[2],c=K1[1]; double u=V(x,a)-V(x,c)-U1[15],T=tanh(u/0.5); double I=U1[14]*(T<0?T:0),G=T<0?U1[14]*(1-T*T)/0.5:0; ADD(a,c,I,G); }
   if(lu(J,n,piv)){o->fehler=1;goto ende;} lus(J,n,piv,r); double mx=0,fd=1; if(dcmod){ for(int i=0;i<n;i++) if(fabs(r[i])>mx) mx=fabs(r[i]); if(mx>lim) fd=lim/mx; mx=0; } for(int i=0;i<n;i++){ double q=r[i]*fd; if(!dcmod){ double g=it<6?25:(it<10?6:1.5); if(q>g)q=g; if(q<-g)q=-g; } x[i]-=q; q=fabs(q); if(q>mx)mx=q; } if(!(mx<1e30)){o->fehler=3;goto ende;}
   if(getenv("LA2DBG")&&((dcmod&&(it<5||it>390))||(!dcmod&&k==0&&it>7))){ int w=0; for(int i=0;i<n;i++) if(fabs(r[i])>fabs(r[w]))w=i; fprintf(stderr,"t %.4f h %.2f it %d mx %g Knoten %d x %g r %g\n",t*1e6,h*1e9,it,mx,w,x[w],r[w]); }
   if(mx<(dcmod?(it>150?5e-3:2e-6):2e-5)){ok=1;break;} }
  if(dcmod){ if(!ok)o->fehler=4; for(int i=0;i<m;i++){ double s=0; for(int j=0;j<m;j++) s+=M->Y[i*m+j]*(V(x,N->La[j])-V(x,N->Lb[j])); il[i]=jl[i]=s; } memcpy(v,x,sizeof(double)*n); memcpy(v1,x,sizeof(double)*n); break; }
  /* Schrittweitenkontrolle */
  double er=0; if(!neu&&kp>-50){ for(int i=0;i<n;i++){ double q=fabs(x[i]-xs[i])/N->tolv; if(q>er)er=q; } for(int f=0;f<N->nF;f++){ int g=N->Fg[f],s=N->Fs[f]; double q=fabs((V(x,g)-V(x,s))-(V(xs,g)-V(xs,s)))/N->tolg; if(q>er)er=q; } }
  if(!ok||er>3.0){ if(k>0){ o->verworfen++; k=er>12&&k>1?k-2:k-1; warte=4; if(!ok)neu=1; continue; } if(!ok){o->fehler=5;break;} }
  /* annehmen */
  double in[MX]; for(int i=0;i<m;i++){ double s=yh[i]; const double*p=M->Y+i*m; for(int j=0;j<m;j++) s+=p[j]*(V(x,N->La[j])-V(x,N->Lb[j])); in[i]=s; }
  double w=N->wc; for(int i=0;i<m;i++){ double jn=(be*j1[i]-ga*j2[i]+w*h*in[i])/(al+w*h); di[i]=(al*in[i]-be*i1[i]+ga*i2[i])*ih; sk[i]=w*(in[i]-jn); j2[i]=j1[i]; j1[i]=jn; i2[i]=i1[i]; i1[i]=in[i]; if(in[i]>o->iLmax[i])o->iLmax[i]=in[i]; if(in[i]<o->iLmin[i])o->iLmin[i]=in[i]; }
  for(int i=0;i<N->nK;i++){kq2[i]=kq1[i];kq1[i]=kqn[i];} for(int f=0;f<N->nF;f++)for(int q=0;q<3;q++){fq2[f][q]=fq1[f][q];fq1[f][q]=fqn[f][q];}
  memcpy(v2,v1,sizeof(double)*n); memcpy(v1,x,sizeof(double)*n); t=tt; o->schritte++; kp=k; int warneu=neu; neu=0;
  /* Fühlzeilen */
  double us[24]; for(int u=0;u<N->nU;u++){ double s=0; const double*a=N->UL+u*m,*c=N->Ud+u*m,*e=N->UR+u*m; for(int j=0;j<m;j++) s+=a[j]*di[j]+c[j]*sk[j]+e[j]*in[j]; us[u]=s; }
  /* Messreihen */
  int gueltig=!warneu||1; if(rn>=RB){ int hl=RB/2; memmove(rt,rt+hl,sizeof(double)*hl); memmove(rv,rv+(size_t)hl*nP,sizeof(double)*hl*nP); rn=hl; i33-=hl;i100-=hl; if(i33<0)i33=0; if(i100<0)i100=0; }
  rt[rn]=t; while(i33+1<rn&&rt[i33+1]<=t-33e-9) i33++; while(i100+1<rn&&rt[i100+1]<=t-100e-9) i100++;
  for(int p=0;p<nP;p++){ const int*kn=N->Pn+4*p; const double*pc=N->Pc+4*p,*pp=N->Pp+8*p; double s=pp[4]; for(int q=0;q<4;q++) if(kn[q]>=0) s+=pc[q]*x[kn[q]]; int a=(int)pp[0]; if(a>=0)s+=pp[1]*us[a]; a=(int)pp[2]; if(a>=0)s+=pp[3]*us[a];
   if(pp[5]>0){ if(o->schritte==1)pf[p]=s; double f=h/(pp[5]+h); pf[p]+=f*(s-pf[p]); s=pf[p]; } pw[p]=s; rv[(size_t)rn*nP+p]=s;
   if(gueltig){ if(s<o->pmin[p]){o->pmin[p]=s;o->tmin[p]=t;} if(s>o->pmax[p]){o->pmax[p]=s;o->tmax[p]=t;} if(s<pp[6])o->tlo[p]+=h; if(s>pp[7])o->thi[p]+=h; if(t>=tnach){ if(s<o->nmin[p])o->nmin[p]=s; if(s>o->nmax[p])o->nmax[p]=s; }
    if(rn>3&&rt[i33]<=t-32e-9){ double f=(t-33e-9-rt[i33])/((i33+1<=rn?rt[i33+1]:t)-rt[i33]); double a0=rv[(size_t)i33*nP+p],a1=rv[(size_t)(i33+1)*nP+p]; if(f<0)f=0; if(f>1)f=1; double S=(s-(a0+f*(a1-a0)))/33e-9*1e-6; if(S>o->s33p[p])o->s33p[p]=S; if(S<o->s33n[p])o->s33n[p]=S; if(t>=tnach&&fabs(S)>o->n33[p])o->n33[p]=fabs(S); }
    if(rn>3&&rt[i100]<=t-99e-9){ double f=(t-100e-9-rt[i100])/((i100+1<=rn?rt[i100+1]:t)-rt[i100]); double a0=rv[(size_t)i100*nP+p],a1=rv[(size_t)(i100+1)*nP+p]; if(f<0)f=0; if(f>1)f=1; double S=(s-(a0+f*(a1-a0)))/100e-9*1e-6; if(S>o->s100p[p])o->s100p[p]=S; if(S<o->s100n[p])o->s100n[p]=S; if(t>=tnach&&fabs(S)>o->n100[p])o->n100[p]=fabs(S); } } }
  rn++;
  /* Bauteilbelastung */
  for(int z=0;z<N->nZ;z++){ const double*p=N->Zp+5*z; double u=V(x,N->Za[z])-V(x,N->Zb[z]),I,e; if(N->Zt[z]==0){double s=u<0?-1:1;I=s*sp(fabs(u)-p[0],p[2],&e)/p[1];}else{I=sp(u-p[0],p[2],&e)/p[1]; if(p[3]>0)I-=sp(-u-p[3],0.15,&e)/p[4];} if(I>o->zI[z])o->zI[z]=I; if(I<o->zIm[z])o->zIm[z]=I; o->zE[z]+=h*I*u; }
  for(int f=0;f<N->nF;f++){ double vs=V(x,N->Fs[f]),vds=V(x,N->Fd[f])-vs,I,a,c,ia; kanal(N,f,V(x,N->Fg[f])-vs,vds,&I,&a,&c,&ia); if(vds>o->fV[f])o->fV[f]=vds; o->fE[f]+=h*I*vds; if(ia>o->fIav[f])o->fIav[f]=ia; o->fEav[f]+=h*ia*vds; if(fabs(I)>o->fI[f])o->fI[f]=fabs(I); }
  /* eFuses */
  for(int e=0;e<N->nE;e++){ const double*p=N->Ep+NEP*e; double*q=o->eo+8*e; double vi=V(x,N->Ea[e]),vo=V(x,N->Eb[e]),G,I=efi(p,zE[e],ilE[e],vi-vo,&G); if(I>q[2])q[2]=I; if(I<q[3])q[3]=I; if(I<0)q[4]+=h*I*I; if(I<-45)q[5]+=h;
   uE[e]=(o->schritte==1||p[14]<=0)?vi:uE[e]+h/(p[14]+h)*(vi-uE[e]);
   if(uE[e]>p[11]) oE[e]+=h; else oE[e]=0; if(oE[e]>=p[13]&&q[1]<0){ q[1]=t; if(zE[e]==0||zE[e]==3){ zE[e]=1;tE[e]=t;aE[e]=I>0?I:0; } }
   if(q[1]>=0&&uE[e]<p[12]){ wE[e]+=h; if(wE[e]>=p[17]){ q[6]=t-q[1]; q[1]=-2-q[1]; wE[e]=0; zE[e]=3; ilE[e]=p[15]*2; } } else if(q[1]>=0) wE[e]=0;
   if(zE[e]==0){ if(I>p[4]) bE[e]+=h; else bE[e]=0; if(I>p[6]) cE[e]+=h; else cE[e]=0; if(vi-vo<p[9]) q[7]+=h; else q[7]=0; if(bE[e]>=p[5]||cE[e]>=p[7]){ zE[e]=1;tE[e]=t;aE[e]=I;q[0]=t; neu=0; } else if(q[7]>=p[10]){ zE[e]=2;tE[e]=t;q[0]=t; } }
   else if(zE[e]==1&&t-tE[e]>=p[8]) zE[e]=2; else if(zE[e]==2&&q[1]<0&&t-tE[e]>=p[16]){ zE[e]=3; ilE[e]=p[15]; }
   else if(zE[e]==3){ if(vi-vo<p[9]) q[7]+=h; else q[7]=0; if(q[7]>=p[10]){zE[e]=2;tE[e]=t;} else if(vi-vo<0.15&&I<p[15]*0.9) zE[e]=0; } }
  /* U2 */
  if(K2[2]>=0){ int bz=K2[2]; double vsh=U2[3]*in[bz]+U2[4]*di[bz]; if(K2[3]>=0)vsh+=us[K2[3]]; f2+=h/(U2[2]+h)*(vsh-f2); if(in[bz]>u2o[3])u2o[3]=in[bz]; if(!pdaus&&t2>1e8){ if(f2>U2[0]){ if(tx2<0){tx2=t;u2o[5]=in[bz];} c2+=h; } else { c2=0; if(U2[9]>0.5)tx2=-1; } if((U2[9]>0.5&&c2>=U2[1])||(U2[9]<0.5&&tx2>=0&&t-tx2>=U2[1])) t2=t+hm; }
   if(!pdaus&&t>=t2-0.01*hm){ pdaus=1; t2=t; if(tnach>1e8)tnach=t; u2o[0]=t; u2o[2]=in[bz]; k=0; neu=1; } }
  /* U1 */
  if(K1[5]>=0){ int bz=K1[5]; double vsh=U1[3]*in[bz]+U1[19]*di[bz]; if(K1[7]>=0)vsh+=us[K1[7]]; f1+=h/(U1[2]+h)*(vsh-f1); if(in[bz]>u1o[3])u1o[3]=in[bz]; if(in[bz]<u1o[8])u1o[8]=in[bz]; if(!hgaus&&t1>1e8){ if(f1>U1[0]){ if(tx1<0){tx1=t;u1o[1]=t;} c1+=h; } else {c1=0;} if(c1>=U1[1]) t1=t+hm; } if(!hgaus&&t>=t1-0.01*hm){ hgaus=1;t1=t;if(tnach>1e8)tnach=t;u1o[0]=t;u1o[6]=in[bz];k=0;neu=1; }
   /* A-C */
   double vac=U1[9]*(V(x,K1[3])-V(x,K1[4])); for(int j=0;j<m;j++){ double a0=N->A0[j],a1=N->AL[j]; if(a0==0&&a1==0)continue; vac+=a0*in[j]+a1*di[j]; for(int q=0;q<N->np;q++) vac+=N->AR[j*N->np+q]*(in[j]-xp[j*N->np+q]); } for(int j=0;j<m;j++) for(int q=0;q<N->np;q++) xp[j*N->np+q]+=(1-exp(-N->pol[q]*h))*(in[j]-xp[j*N->np+q]);
   if(!acinit){fac=vac;acinit=1;} fac+=h/(U1[17]+h)*(vac-fac); u1o[9]=fac;
   if(U1[8]>0.5){ if(!dgaus&&tr>1e8){ if(fac<U1[6]) cr+=h; else if(U1[8]<1.5||cr==0) cr=0; else cr+=h; if(cr>=U1[7]) tr=t+hm; } if(!dgaus&&t>=tr-0.01*hm&&tr<1e8){ dgaus=1;dgein=0;tr=1e9;cr=0;tdg=t; if(u1o[2]<0){u1o[2]=t; double s=0; s=in[bz]; u1o[7]=s;} u1o[10]+=1; k=0;neu=1; tfw=0; }
    if(dgaus){ if(vac>U1[12]) tfw+=h; else tfw=0; if(tfw>=U1[13]){ dgaus=0;dgein=1;tfw=0;k=0;neu=1; } } }
   if(K1[6]>=0){ double vs=pw[K1[6]]; if(vs<U1[16]){ u1o[5]+=h; if(tx1<0)u1o[11]+=h; if(u1o[4]<0)u1o[4]=t; } } }
  /* Schalterzeitpunkte: Neustart mit kleinem Schritt */
  for(int s=0;s<N->nS;s++){ double a=N->Sp[5*s+2],c=N->Sp[5*s+3]; if(fabs(t-a)<0.3*hm||fabs(t-c)<0.3*hm){k=0;neu=1;} } for(int i=0;i<N->nI;i++) if(fabs(t-N->Ip[4*i+3])<0.3*hm){k=0;neu=1;}
  if(N->ndump>0&&o->nsp<N->ndump&&t>=tdump){ double*q=o->spur+(size_t)o->nsp*N->ncol; q[0]=t; for(int c=1;c<N->ncol;c++) q[c]=c-1<nP?pw[c-1]:in[c-1-nP]; o->nsp++; tdump=t+(N->tend-N->tstart)/N->ndump; }
  if(neu){warte=2;continue;}
  if(er<0.35){ if(warte>0)warte--; else if(ldexp(hm,k+1)<=N->hmax*1.0001&&k<NK_-1){k++;warte=1;} } else if(er<1.0){ if(warte<1)warte=1; }
 }
 memcpy(v,v1,sizeof(double)*n); if(!dcmod){memcpy(il,i1,sizeof(double)*m);memcpy(jl,j1,sizeof(double)*m);}
 ende: for(int i=0;i<n;i++) o->vend[i]=v[i]; for(int i=0;i<m;i++) o->iend[i]=il[i]; free(xp);free(pf);free(pw);free(rt);free(rv); return o->fehler; }
/* Kleines Netz an den Bausteinanschlüssen (R, C, Dioden) hinter vorgegebenen Spannungsverläufen; rückwärtiges Eulerverfahren mit Unterteilung, Newton.
   Knoten 0..n-1 unbekannt, 1000+s = Verlauf s, -1 = Masse. D: a->b, V0, Rs. Ausgabe: X nt x n */
static double kn(const double*v,const double*w,int k){ return k<0?0:(k>=1000?w[k-1000]:v[k]); }
int la2_pin(int n,int nt,int ns,int nR,int nC,int nD,int nJ,const int*R,const double*g,const int*C,const double*c,const int*D,const double*dp,const int*Jk,const double*Jw,const double*t,const double*W,int unter,double*X){
 double v[16],vo[16],A[256],r[16],w[64],wo[64]; int piv[16]; if(n>16||ns>64) return 9;
 for(int i=0;i<n;i++) v[i]=X[i]; for(int s=0;s<ns;s++) wo[s]=W[s];
 for(int k=0;k<nt;k++){ double T=k?t[k]-t[k-1]:1e-3; int m=k?unter:60; for(int u=0;u<m;u++){ double h=T/m; if(k) for(int s=0;s<ns;s++) w[s]=W[(size_t)(k-1)*ns+s]+(W[(size_t)k*ns+s]-W[(size_t)(k-1)*ns+s])*(u+1.0)/m; else for(int s=0;s<ns;s++) w[s]=W[s];
   memcpy(vo,v,sizeof(double)*n); int ok=0; for(int it=0;it<40;it++){ memset(A,0,sizeof(A)); for(int i=0;i<n;i++){r[i]=1e-9*v[i];A[i*n+i]=1e-9;}
     #define AP(a,b,I,G) { if((a)>=0&&(a)<1000){r[a]+=(I);A[(a)*n+(a)]+=(G); if((b)>=0&&(b)<1000)A[(a)*n+(b)]-=(G);} if((b)>=0&&(b)<1000){r[b]-=(I);A[(b)*n+(b)]+=(G); if((a)>=0&&(a)<1000)A[(b)*n+(a)]-=(G);} }
     for(int i=0;i<nR;i++){ int a=R[2*i],b=R[2*i+1]; double I=g[i]*(kn(v,w,a)-kn(v,w,b)); AP(a,b,I,g[i]); }
     for(int i=0;i<nC;i++){ int a=C[2*i],b=C[2*i+1]; double G=c[i]/h,I=G*((kn(v,w,a)-kn(v,w,b))-(kn(vo,wo,a)-kn(vo,wo,b))); AP(a,b,I,G); }
     for(int i=0;i<nD;i++){ int a=D[2*i],b=D[2*i+1]; double e,q=sp(kn(v,w,a)-kn(v,w,b)-dp[2*i],0.03,&e); double I=q/dp[2*i+1],G=e/dp[2*i+1]; AP(a,b,I,G); }
     for(int i=0;i<nJ;i++) if(Jk[i]>=0) r[Jk[i]]+=Jw[i];
     if(lu(A,n,piv)) return 1; lus(A,n,piv,r); double mx=0; for(int i=0;i<n;i++){ double q=r[i],l=it<12?50:2; if(q>l)q=l; if(q<-l)q=-l; v[i]-=q; if(fabs(q)>mx)mx=fabs(q); } if(mx<1e-6){ok=1;break;} } if(!ok) return 2; memcpy(wo,w,sizeof(double)*ns); }
  for(int i=0;i<n;i++) X[(size_t)k*n+i]=v[i]; }
 return 0; }
