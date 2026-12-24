from LA1_tab8 import *
R1b=dict(R1); R1b['FCS2']=(4.7,100e-9)
R0b=dict(R0); R0b['FCS2']=(4.7,100e-9)
PIN=dict(CS1F=(10.,10e-9,True),CSR=dict(RC=22.),u11=(100.,100e-9))
S10={'R2':dict(R1b,**PIN),'R2 o. Elko':dict(R0b,**PIN)}
if __name__=='__main__': rechne_tab(sys.argv[1].split(';'),sys.argv[2].split(','),S10)
