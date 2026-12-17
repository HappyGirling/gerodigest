"""Build docs/data/articles.json (on-topic papers only) from data/articles.csv."""
import csv,json
def build():
    R=[r for r in csv.DictReader(open('data/articles.csv')) if r['relevant']=='1']
    J=sorted({r['journal'] for r in R}); ji={j:i for i,j in enumerate(J)}
    json.dump({'journals':J,'rows':[[r['pmid'],r['doi'],r['title'],ji[r['journal']],int(r['year']),r['date'],r['kind'],int(r['score']),r['result'],r.get('authors','')] for r in R]},open('docs/data/articles.json','w'),ensure_ascii=False,separators=(',',':'))
    return len(R)
def write_latest(rows):
    """rows: CSV-format rows just added. Writes docs/data/latest.json for the newsletter (only if there are on-topic ones)."""
    import datetime
    R=[r for r in rows if str(r[8])=='1']
    if not R: return 0
    R.sort(key=lambda r:-int(r[10]))
    def au(a):
        p=[x.strip() for x in a.split(';') if x.strip()] if ';' in a else [x.strip() for x in a.split(',') if x.strip()]
        return a if len(p)<=3 else ', '.join(p[:3])+' et al.'
    items=[{'title':r[2],'result':r[7],'journal':r[3],'authors':au(r[11]) if len(r)>11 else '','url':('https://doi.org/'+r[1]) if r[1] else 'https://pubmed.ncbi.nlm.nih.gov/'+str(r[0])+'/'} for r in R[:30]]
    json.dump({'date':datetime.date.today().isoformat(),'total':len(R),'items':items},open('docs/data/latest.json','w'),ensure_ascii=False,indent=1)
    return len(R)
if __name__=='__main__': print('on-topic',build())
