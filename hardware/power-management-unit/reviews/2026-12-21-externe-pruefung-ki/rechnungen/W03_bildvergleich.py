#!/usr/bin/env python3
"""W03: Vergleicht Oszillogramme verschiedener TI-Dokumente Bildpunkt für Bildpunkt.
Frage: Stammt ein Bild wirklich vom genannten Baustein? (JPEG-Rauschen: mittlere Abweichung einiger Graustufen; verschiedene Messungen: Kurven liegen woanders)"""
import numpy as np, sys
from PIL import Image
B='A/notizen/W03_bilder/'
paare=[('tps4811-021.png','tps48111evm-004.png','SLUSEE5E Bild 9-13 („TPS48110Q1“) gegen SLUUCK8 Bild 5-9 (TPS48111Q1EVM)'),
('tps4811-006.png','sluuco3-002.png','SLUSEE5E Bild 9-4 gegen SLUUCO3A Bild 5-4 (TPS48110Q1EVM)'),
('tps4811-007.png','sluuco3-003.png','SLUSEE5E Bild 9-5 gegen SLUUCO3A Bild 5-5 (TPS48110Q1EVM)'),
('tps4811-006.png','tps48111evm-000.png','SLUSEE5E Bild 9-4 gegen SLUUCK8 Bild 5-5 (TPS48111Q1EVM)'),
('tps4811-007.png','tps48111evm-001.png','SLUSEE5E Bild 9-5 gegen SLUUCK8 Bild 5-6 (TPS48111Q1EVM)'),
('tps4811-014.png','sluuco3-004.png','SLUSEE5E Bild 9-9 gegen SLUUCO3A Bild 5-6 (TPS48110Q1EVM)'),
('tps4811-014.png','tps48111evm-002.png','SLUSEE5E Bild 9-9 gegen SLUUCK8 Bild 5-7 (TPS48111Q1EVM)'),
('ds1211_35-008.png','tps1211evm16-000.png','SLUSEQ9E Bild 9-12 (TPS12111-Q1) gegen SLUUCO4 Bild 5-9 (TPS1211Q1EVM, laut Stückliste TPS12110)'),
('lm74930-022.png','sluucw6-007.png','SNOSDF6 Bild 8-13 gegen SLUUCW6 Bild 2-7 (LM74930Q1EVM)')]
for a,b,t in paare:
    A=np.asarray(Image.open(B+a).convert('RGB')).astype(int); C=np.asarray(Image.open(B+b).convert('RGB')).astype(int)
    if A.shape!=C.shape: print(t,'verschiedene Größe'); continue
    d=np.abs(A-C).max(2); f=d[:634]
    # farbige Kurvenpunkte (Sättigung) in beiden Bildern, Anteil ohne Partner im Umkreis von 1 Bildpunkt
    def farbig(X): return (X.max(2)-X.min(2)>90)
    fa,fc=farbig(A)[:634,18:1014],farbig(C)[:634,18:1014]
    def weit(M):
        W=M.copy()
        for dy in(-1,0,1):
            for dx in(-1,0,1): W|=np.roll(np.roll(M,dy,0),dx,1)
        return W
    na=(fa&~weit(fc)).sum()/max(fa.sum(),1); nc=(fc&~weit(fa)).sum()/max(fc.sum(),1)
    print('%-85s mittlere Abweichung %.2f, Bildpunkte mit Abweichung > 60: %.3f %%, Kurvenpunkte ohne Partner %.1f %% / %.1f %% -> %s'%(t,d.mean(),100*(f>60).mean(),100*na,100*nc,'DIESELBE Messung' if na<.03 and nc<.03 else 'verschiedene Messungen'))
