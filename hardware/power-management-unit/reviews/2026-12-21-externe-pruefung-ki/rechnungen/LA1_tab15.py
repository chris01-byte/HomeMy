#!/usr/bin/python3.12
"""LA1: Bausteine der Abhilfe einzeln, jeweils nur diese eine Änderung am heutigen Stand"""
from LA1_tab12 import *
E1={'1 R7-R10 47':dict(RG=47.),'1 R7-R10 100':dict(RG=100.),'1 Elko 220u 0,19':dict(BULK=(220e-6,.04,14e-9,.15)),'1 Elko 220u 0,05':dict(BULK=(220e-6,.05,14e-9,.001)),'1 C1 1u':dict(C1=(1e-6,'CX7S',0.)),'1 C21/C26 1u':dict(CEF=(1e-6,'CX7S',0.)),'1 C21/C26 4,7u':dict(CEF=(4.7e-6,'CX7S',0.)),'1 C21/C26 4,7u+0,15':dict(CEF=(4.7e-6,'CX7S',.15)),
 '1 Klemmdiode IN':dict(KIN=(None,8e-9,5.5e-3)),'1 D2 breit':dict(D2='breit'),'1 2x4,7u an RSH2':dict(CX=(2,4.7e-6,'CX7S',4e-3)),'1 VS-Filter':dict(VSRC=(100.,1e-6,'CX7R',True)),'1 CS-Filter U2':dict(FCS2=(4.7,100e-9)),'1 Diode auf R415':dict(R415=(4.,'diode',0.,3e-9)),'1 R400 4,7k':dict(R400=4700.),'1 D404 x4':dict(D404b=(4.,3e-9)),'1 Eingang 4,7u+0,33':dict(INRC=(4.7e-6,'CX7S',.33,2e-9))}
if __name__=='__main__':
    for ev,ec in (('J3 Klemme','typ'),('J3 Klemme','hart'),('SYS Motion aus','typ'),('J9 Klemme','hart'),('Stopp 110 A','hart')):
        if len(sys.argv)<2 or ev in sys.argv[1]: rechne_tab([ev],[ec],E1,maxz=float(sys.argv[2]) if len(sys.argv)>2 else 560)
