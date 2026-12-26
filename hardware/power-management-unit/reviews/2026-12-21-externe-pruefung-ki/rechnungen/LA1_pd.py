import numpy as np,sys; sys.dont_write_bytecode=True
from LA1_netz import *
for tag in ('2MHz','50kHz'):
    P=Platine(tag)
    T=['RSH1_1','D1_1','Q123D','VSB','Q456S','AT','C408_1','C4910_1','D404_1','RSH2_1','C21_1','C26_1','CT','Q7D','Q8D','Q8S','Q9S','Q10S','SRCT','Q10D','J3','J5','J8_1','C312_1','C313_1','D60_1',
       'J4','J6','J8_2','D1_2','C408_2','C4910_2','D404_2','U3GND','U4GND','C21_2','C26_2','C312_2','C313_2','D60_2','U2GND','U1GND','C1_2','D2_1','D2_2','TP15','J12_1','Q40S','CB_1','CB_2','CX_1','CX_2','DN_1','DN_2','R415_1','R415_2']
    i=[P.ix[t] for t in T]; L=P.L[np.ix_(i,i)]; Li=np.linalg.inv(L); W=list(P.M)
    M=np.array([P.M[w][i] for w in W]); S=M@Li@M.T
    print(tag,'Mindest-Eigeninduktivität (nH) je Leitung:',{w:round(S[k,k]*1e9,2) for k,w in enumerate(W)})
    print('   Eigenwerte der Leitungsgruppe S (nH):',np.round(np.linalg.eigvalsh(S)*1e9,2))
