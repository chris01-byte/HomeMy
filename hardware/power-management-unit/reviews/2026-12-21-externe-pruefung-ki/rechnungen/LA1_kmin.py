import sys; sys.dont_write_bytecode=True
from LA1_tab15 import *
from LA1_netz import netz,platine
import io,contextlib
for nm,s in (('1 D2 breit',E1['1 D2 breit']),('1 2x4,7u an RSH2',E1['1 2x4,7u an RSH2']),('K4',K4('typ')),('K4 hart',K4('hart')),('OE47',OE47('typ')),('heute',{})):
    for km in (8e-4,2e-4):
        with contextlib.redirect_stdout(io.StringIO()): netz(dict(EC['typ'],**s,KMIN=km))
        print(nm,km,'kleinste Eigeninduktivität %.4f nH'%platine('2MHz').eig)
rechne_tab(['J3 Klemme'],['typ','hart'],{'1 D2 breit (voll)':dict(D2='breit',KMIN=2e-4),'1 2x4,7u (voll)':dict(CX=(2,4.7e-6,'CX7S',4e-3),KMIN=2e-4),'K4 (voll)':lambda e:dict(K4(e),KMIN=2e-4),'heute (voll)':dict(KMIN=2e-4)})
