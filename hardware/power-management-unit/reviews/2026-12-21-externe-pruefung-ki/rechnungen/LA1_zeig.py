import json,sys
from LA1_kenn import GR,verletzt,reserve10
D={}
for l in open('LA1_tab.jsonl'): x=json.loads(l); D[(x['ev'],x['ec'],x['satz'])]=x['r']
def zeile(k,sp): r=D[k]; return '%-15s %-6s %-26s '%k+' '.join('%s=%s'%(s,('%.1f'%r[s]) if s in r else '-') for s in sp)
if __name__=='__main__':
    f=sys.argv[1]; sp=sys.argv[2].split(',')
    for k in D:
        if f in '|'.join(k) and 'FEHLER' not in D[k]:
            if sp==['!']:
                r=D[k]; s=[]
                for g in GR:
                    if g in r and (verletzt(g,r[g]) or not reserve10(g,r[g])): s.append('%s%s=%.1f'%('!!' if verletzt(g,r[g]) else '! ',g,r[g]))
                print('%-15s %-6s %-26s '%k+' '.join(s))
            else: print(zeile(k,sp))
