from LA1_tab8 import *
W=dict(RG=100.,D2='breit',KIN=(51.5,3e-9,5.5e-3),C1=(1e-6,'CX7S',0.),VSRC=(100.,1e-6,'CX7R',True),FCS2=(4.7,100e-9),BULK=(220e-6,.02,10e-9,.13))
def ohne(k): w=dict(W); w.pop(k); return w
S11={'W':W}; S11.update({'W ohne '+k:ohne(k) for k in W})
if __name__=='__main__': 
    s=S11 if len(sys.argv)<4 else {k:S11[k] for k in sys.argv[3].split(',')}
    rechne_tab(sys.argv[1].split(';'),sys.argv[2].split(','),s)
