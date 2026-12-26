from LA1_tab import *
B220=dict(BULK=(220e-6,.02,10e-9,.13),RG=100.)
S={'RG100 B220 D2':dict(D2='breit',**B220),'RG100 B220 D2 CE1':dict(D2='breit',CEF=(1e-6,'CX7S',0.),**B220),'RG100 B220 D2 CE4.7':dict(D2='breit',CEF=(4.7e-6,'CX7S',0.),**B220),'RG100 B220 D2 CX2':dict(D2='breit',CX=(2,4.7e-6,'CX7S',4e-3),**B220),'RG100 B220 D2 CX2 CE4.7':dict(D2='breit',CX=(2,4.7e-6,'CX7S',4e-3),CEF=(4.7e-6,'CX7S',0.),**B220)}
if __name__=='__main__': rechne_tab(['J3 Klemme'],['typ','hart'],S)
