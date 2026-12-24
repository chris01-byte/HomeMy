import sys; sys.dont_write_bytecode=True
import json,LA3_modell2 as M, LA2_voll as V
W=V.WK.replace('LA2_work','LA3_work')
for n in sys.argv[1].split(','):
    D=json.load(open(W+'m2_%s.json'%n)); print('=====',n)
    for e,d in D.items():
        T,X=d['T'],d['W']; o=[]
        for k,g in V.GRENZ.items():
            lo=k.endswith('|min'); t=[w[k] for a,w in zip(T,X) if a=='typ' and k in w]; z=[w[k] for a,w in zip(T,X) if a[0]=='z' and k in w]; c=[w[k] for a,w in zip(T,X) if a[0]!='z' and a!='typ' and k in w]
            if not(t and z and c): continue
            f=min if lo else max; b=[t[0],f(z),f(c)]
            if V.mark(k,f(b))!='ok' or k in('U1.VS|min','U2.SRC|min','U3.IN|max','U2.CS-|s33|max') : o.append('%s %.1f/%.1f/%.1f%s'%(k.replace('|max','^').replace('|min','v'),*b,{'!!':'!!',' !':'!','ok':''}[V.mark(k,f(b))]+('(%d%%)'%(100*sum((q<g if lo else q>g) for q in z)/len(z)) if V.mark(k,f(z))=='!!' else '')))
        Z=[w for a,w in zip(T,X) if a[0]=='z']; q=lambda k,fn: 100*sum(fn(w[k]) for w in Z)/len(Z)
        print(e,'| Ioff typ %.0f max %.0f | U1 mit aus %.0f %% | OVP %.0f %% | por %.0f %% | EN<.41 %.0f %% ||'%(X[0]['U2 Ioff'],max(w['U2 Ioff'] for w in X),q('U1 toff',lambda x:x>0),q('OVP3',lambda x:x>0),q('tpor',lambda x:x>0) if 'tpor' in Z[0] else -1,q('U1.EN|min',lambda x:x<.41)),'; '.join(o))
