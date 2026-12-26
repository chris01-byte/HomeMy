#!/usr/bin/python3.12
"""LA1: Einfluss der weggelassenen Gegenwiderstände (GRM) und der Frequenzabhängigkeit (RSK) auf die Ergebnisse"""
from LA1_w23 import *
import time
def zeig(nm,ev,ec,plus):
    q=dict(EC[ec]); q.update(EV[ev][0](ec)); q.update(F[nm](ec) if callable(F[nm]) else F[nm]); q.update(plus); t0=time.time()
    try: r=kenn(lauf('grm_%d'%os.getpid(),q,EV[ev][1],timeout=240))
    except Exception as e: print(nm,ev,ec,plus,'FEHLER',str(e)[-150:],'%.0f s'%(time.time()-t0),flush=True); return
    print('%-6s %-16s %-5s %-32s %4.0f s | VS %.1f..%.1f CS1 %.1f..%.1f SRC %.1f SR33 %.0f SR100 %.0f VDS7 %.0f I7 %.0f IN3 %.1f..%.1f IN4 %.1f..%.1f SYS %.1f..%.1f i3 %.0f PD %.1f CD1 %.2f CD2 %.2f'%(nm,ev,ec,plus,time.time()-t0,r['VS1min'],r['VS1max'],r['CS1min'],r['CS1max'],r['SRCmin'],r['SR33'],r['SR100'],r['VDS7'],r['I7'],r['IN3min'],r['IN3max'],r['IN4min'],r['IN4max'],r['SYSmin'],r['SYSmax'],r['i3min'],r['PDmax'],r['CD1min'],r['CD2max']),flush=True)
if __name__=='__main__':
    for g in (.5,.2,.1,.03): zeig('heute','J3 Klemme','typ',dict(GRM=g))
    zeig('heute','J3 Klemme','typ',dict(GRM=.1,RSK=.69))
