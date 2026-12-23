from LA1_tab import *
B=dict(BULK=(220e-6,.02,10e-9,.13),RG=100.,D2='breit')
S={'B0':dict(**B),'B0 CE1 0,33':dict(CEF=(1e-6,'CX7S',.33),CPIN=100e-9,**B),'B0 CE1 0,33 o. Pin':dict(CEF=(1e-6,'CX7S',.33),**B),'B0 CE4.7 0,15':dict(CEF=(4.7e-6,'CX7S',.15),CPIN=100e-9,**B),'B0 CE4.7 0,1 o. Pin':dict(CEF=(4.7e-6,'CX7S',.1),**B),'B0 CE4.7 0,2':dict(CEF=(4.7e-6,'CX7S',.2),**B),'B0 KIN':dict(KIN=(51.5,3e-9,5.5e-3),**B),'B0 CE1 KIN':dict(CEF=(1e-6,'CX7S',0.),KIN=(51.5,3e-9,5.5e-3),**B)}
if __name__=='__main__': rechne_tab(['J3 Klemme'],['hart','weich'],S)
