from LA1_tab import *
O=dict(RG=100.,C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.))
S={'O1':dict(**O),'O1 D2':dict(D2='breit',**O),'O1 D2 Kabeldiode':dict(D2='breit',DKAB=True,**O),'O1 D2 10u':dict(D2='breit',C408N=10e-6,**O)}
if __name__=='__main__': rechne_tab(['J3 Klemme'],['typ','hart'],S)
