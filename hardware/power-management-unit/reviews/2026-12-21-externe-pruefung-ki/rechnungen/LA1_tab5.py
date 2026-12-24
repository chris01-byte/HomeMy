from LA1_tab import *
B=dict(BULK=(220e-6,.02,10e-9,.13),RG=100.,D2='breit',KIN=(51.5,3e-9,5.5e-3))
S={'heute':{},'K0':dict(**B),'K0 IN':dict(INRC=(4.7e-6,'CX7S',.33,2e-9),VSRC=(100.,1e-6,'CX7R',True),**B),'K0 IN D404x4':dict(INRC=(4.7e-6,'CX7S',.33,2e-9),VSRC=(100.,1e-6,'CX7R',True),D404b=(4.,3e-9),**B)}
if __name__=='__main__': rechne_tab(['SYS Motion an','SYS Motion aus'],['typ','hart'],S)
