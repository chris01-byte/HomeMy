import json,collections,sys
d=json.load(open(sys.argv[1]))
for k in ('violations','unconnected_items','schematic_parity'):
    print('##',k,len(d[k]),dict(collections.Counter((x['type'],x['severity']) for x in d[k])))
    for x in d[k]:
        print('  ',x['type'],'|',x['description'][:140],'|',' ;; '.join('%s (%.2f|%.2f)'%(i['description'][:85],i['pos']['x'],i['pos']['y']) for i in x['items']))
