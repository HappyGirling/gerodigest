import json,sys,re
d=json.load(open('batch500.json')); a,b=int(sys.argv[1]),int(sys.argv[2])
def trim(ab,n=520):
    m=re.search(r'(RESULTS?|FINDINGS|MAIN OUTCOME MEASURES|Results?):',ab)
    t=ab[m.start():] if m else ab[max(0,len(ab)-n-150):]
    return t[:n] if len(t)>n else t
for i in range(a,min(b,len(d))):
    o=d[i]; print('[%d] %s | %s | %s'%(i,o['journal'][:18],o['title'][:130],o['ptype'][:14])); print('   ',trim(o['abstract']))
