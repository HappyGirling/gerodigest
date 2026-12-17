"""Daily step 2: read tmp/summaries.json (list of {"i","r","k","s","t"} per article index in tmp/new_meta.json), validate, append to data/articles.csv, rebuild docs/data/articles.json."""
import json,csv
meta=json.load(open('tmp/new_meta.json')); S=json.load(open('tmp/summaries.json'))
by={e['i']:e for e in S}
assert set(by)==set(range(len(meta))), 'summaries do not cover every article index'
KS={'human','animal','cell','theory','review'}
rows=[]
for i,m in enumerate(meta):
    e=by[i]
    assert e['k'] in KS and e['s'] in (1,2,3,4,5) and e['r'] in (0,1) and e['t'].strip() and len(e['t'].split())<=45,('bad entry',i)
    rows.append([m['pmid'],m['doi'],m['title'],m['journal'],m['year'],m['date'],m['type'],e['t'].strip(),e['r'],e['k'],e['s']])
with open('data/articles.csv','a',newline='') as f: csv.writer(f).writerows(rows)
R=[r for r in csv.DictReader(open('data/articles.csv')) if r['relevant']=='1']
J=sorted({r['journal'] for r in R}); ji={j:i for i,j in enumerate(J)}
json.dump({'journals':J,'rows':[[r['pmid'],r['doi'],r['title'],ji[r['journal']],int(r['year']),r['date'],r['kind'],int(r['score']),r['result']] for r in R]},open('docs/data/articles.json','w'),ensure_ascii=False,separators=(',',':'))
print('added',len(rows),'on-topic total',len(R))
