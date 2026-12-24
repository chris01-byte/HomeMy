from LA1_tab import *
R0=dict(RG=100.,D2='breit',KIN=(51.5,3e-9,5.5e-3),INRC=(4.7e-6,'CX7S',.33,2e-9),VSRC=(100.,1e-6,'CX7R',True),FCS2=(10.,47e-9))
R1=dict(BULK=(220e-6,.02,10e-9,.13),**R0)
O=dict(RG=100.,C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.))
S={'heute':{},'R0':R0,'R1':R1,'O':O}
if __name__=='__main__':
    ev=sys.argv[1].split(';'); ec=sys.argv[2].split(','); sn=sys.argv[3].split(',') if len(sys.argv)>3 else list(S)
    rechne_tab(ev,ec,{k:S[k] for k in sn})
