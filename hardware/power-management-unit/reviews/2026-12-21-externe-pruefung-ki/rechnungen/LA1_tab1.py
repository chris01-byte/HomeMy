from LA1_tab import *
B220=dict(BULK=(220e-6,.02,10e-9,.13)); B100=dict(BULK=(100e-6,.03,10e-9,.27))
S={'heute':{},'B220/0,15':B220,'B100/0,30':B100,'RG100':dict(RG=100.),'RG100 B220':dict(RG=100.,**B220),'RG100 B100':dict(RG=100.,**B100)}
if __name__=='__main__': rechne_tab(['J3 Klemme'],['typ','hart'],S)
