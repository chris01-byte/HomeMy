from LA1_tab8 import *
K=dict(DKL=(.45,6e-3,3e-9,51.5))
S9={'R0 Klemmdiode':dict(**R0,**K),'R0 Klemmdiode CS1F':dict(CS1F=(22.,10e-9,True),**R0,**K),'heute Klemmdiode':dict(**K)}
if __name__=='__main__': rechne_tab(['Zuleitung'],['typ','hart'],S9)
