"""Build docs/data/articles.json (on-topic papers only) from data/articles.csv."""
import csv,json
def build():
    R=[r for r in csv.DictReader(open('data/articles.csv')) if r['relevant']=='1']
    J=sorted({r['journal'] for r in R}); ji={j:i for i,j in enumerate(J)}
    json.dump({'journals':J,'rows':[[r['pmid'],r['doi'],r['title'],ji[r['journal']],int(r['year']),r['date'],r['kind'],int(r['score']),r['result'],r.get('authors','')] for r in R]},open('docs/data/articles.json','w'),ensure_ascii=False,separators=(',',':'))
    return len(R)
if __name__=='__main__': print('on-topic',build())
