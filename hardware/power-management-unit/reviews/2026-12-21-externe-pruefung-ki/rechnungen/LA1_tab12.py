from LA1_tab8 import *
def K(e):   # empfohlener Satz mit Kupferänderung; Streuung des Puffers je Ecke
    b={'typ':(220e-6,.02,10e-9,.13),'hart':(264e-6,.015,10e-9,.115),'weich':(130e-6,.04,10e-9,.145)}[e]
    return dict(RG=100.,R400=4700.,D2='breit',KIN=(None,3e-9,5.5e-3),C1=(1e-6,'CX7S',0.),VSRC=(100.,1e-6,'CX7R',True),FCS2=(4.7,100e-9),BULK=b,CS1F=(10.,10e-9,True),CSR=dict(RC=22.),u11=(100.,100e-9))
def K2(e): return dict(K(e),C4=10e-9,C11=10e-9,U30R=(47.,True))
def KD(e): return dict(K(e),DKAB=True)
def OB(e): return dict(O,R400=4700.)
def OBE(e): return dict(OB(e),BULK={'typ':(220e-6,.02,40e-9,.13),'hart':(264e-6,.015,40e-9,.115),'weich':(130e-6,.04,40e-9,.145)}[e])
def O3(e): return dict(OB(e),C4=10e-9,C11=10e-9)
def O3D(e): return dict(O3(e),DKAB=True)
def O3E(e): return dict(OBE(e),C4=10e-9,C11=10e-9)
def O3ED(e): return dict(O3E(e),DKAB=True)
def OE47(e): return dict(O3E(e),C1=(.47e-6,'CX7R',0.))
def OE47D(e): return dict(OE47(e),DKAB=True)
def K50(e): return dict(K2(e),tag='50kHz')
def H50(e): return dict(tag='50kHz')
def KRG(x): return lambda e: dict(K2(e),RG=x)
def K3(e):   # endgültiger Satz: 220 uF/100 V (KYC, 0,05 Ohm max. bei 20 °C) mit 0,15 Ohm
    b={'typ':(220e-6,.04,14e-9,.15),'hart':(264e-6,.02,14e-9,.1485),'weich':(130e-6,.12,14e-9,.1515)}[e]
    return dict(K2(e),BULK=b,KIN=(None,8e-9,5.5e-3),CS1F=(4.7,10e-9,True),CSR=dict(RC=10.))
def K4(e): return dict(K3(e),CEF=(1e-6,'CX7S',0.))
def K4S(e): return dict(K4(e),KIN=(None,8e-9,.12))
def K4o(*k):
    def f(e):
        q=dict(K4(e)); [q.pop(x) for x in k]; return q
    return f
def K4D(e): return dict(K4(e),DKL=(.45,6e-3,3e-9,51.5))
def K4KD(e): return dict(K4(e),DKAB=True)
def K4U(e): return dict(K4(e),D1U=(.75,6e-3))
def K4UD(e): return dict(K4(e),D1U=(.75,6e-3),DKL=(.45,6e-3,1.5e-9,51.5))
def K4UI(e): return dict(K4(e),D1U=(.75,6e-3),INRC=(4.7e-6,'CX7S',.1,2e-9))
S12={'K4 D1 einseitig':K4U,'K4 D1 einseitig+Diode':K4UD,'K4 D1 einseitig+4u7':K4UI,'K4 Eingangsdiode':K4D,'K4+Kabeldiode':K4KD,'K4 SMDJ':K4S,'K4 ohne Elko':K4o('BULK'),'K4 ohne C1':K4o('C1'),'K4 ohne KIN':K4o('KIN'),'K4 ohne D2 breit':K4o('D2'),'K4 ohne RG':K4o('RG'),'K4 ohne FCS2':K4o('FCS2'),'K4 ohne VSRC':K4o('VSRC'),'K4 ohne CEF':K4o('CEF'),'K4 ohne C4 C11':K4o('C4','C11'),'K4 ohne R400':K4o('R400'),'K4':K4,'K3':K3,'K2 50kHz':K50,'heute 50kHz':H50,'K2 RG47':KRG(47.),'K2 RG82':KRG(82.),'K2 RG120':KRG(120.),'OE47':OE47,'OE47+Diode':OE47D,'O3':O3,'O3+Diode':O3D,'O3+Elko':O3E,'O3+Elko+Diode':O3ED,'K':K,'K2':K2,'K+Kabeldiode':KD,'O2':OB,'O2+Elko':OBE,'heute':{}}
if __name__=='__main__': rechne_tab(sys.argv[1].split(';'),sys.argv[2].split(','),{k:S12[k] for k in sys.argv[3].split(',')})
