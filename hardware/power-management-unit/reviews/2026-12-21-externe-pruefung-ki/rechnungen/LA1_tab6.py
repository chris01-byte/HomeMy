from LA1_tab import *
G=dict(RG=100.,D2='breit',KIN=(51.5,3e-9,5.5e-3),INRC=(4.7e-6,'CX7S',.33,2e-9),VSRC=(100.,1e-6,'CX7R',True))
B=dict(BULK=(220e-6,.02,10e-9,.13))
S={'L2 ohne Elko':dict(**G),'L1 mit Elko':dict(**G,**B),'L1 F10/22n':dict(FCS2=(10.,22e-9),**G,**B),'L1 F10/47n':dict(FCS2=(10.,47e-9),**G,**B),'L2 F10/47n':dict(FCS2=(10.,47e-9),**G),'L1 F10/47n C11 C4 10n':dict(FCS2=(10.,47e-9),C11=10e-9,C4=10e-9,**G,**B),'L1 F10/47n C12 220p':dict(FCS2=(10.,47e-9),C12=220e-12,**G,**B)}
if __name__=='__main__': rechne_tab(['J3 Klemme'],['typ','hart'],S)
