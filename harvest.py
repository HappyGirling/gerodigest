"""Resumable harvest of all PubMed articles (with abstracts) of the core journals. Usage: python3 harvest.py [max_seconds]"""
import json,subprocess,urllib.parse,time,re,sqlite3,sys
import xml.etree.ElementTree as ET
T0=time.time(); LIM=float(sys.argv[1]) if len(sys.argv)>1 else 500
J=json.load(open('journals.json'))['core']
E='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
db=sqlite3.connect('harvest.db')
db.execute('create table if not exists art(pmid text primary key,doi text,title text,journal text,year int,seen text,abstract text,ptype text,result text,relevant int,kind text,score int)')
db.execute('create table if not exists done(ta text,year int,n int,primary key(ta,year))')
def get(u):
    for k in range(5):
        r=subprocess.run(['curl','-s','-m','60',u],capture_output=True,text=True).stdout
        if r and not r.lstrip().startswith('<!DOCTYPE') and 'error' not in r[:200].lower(): return r
        time.sleep(2+2*k)
    return ''
def ids_for(ta,y):
    t='"%s"[ta] AND hasabstract AND (journal article[pt] OR review[pt]) NOT (erratum[pt] OR comment[pt] OR editorial[pt] OR retracted publication[pt])'%ta
    q=urllib.parse.urlencode({'db':'pubmed','retmode':'json','retmax':10000,'datetype':'pdat','mindate':y,'maxdate':y,'term':t})
    for k in range(5):
        try: return json.loads(get(E+'esearch.fcgi?'+q))['esearchresult']['idlist']
        except Exception: time.sleep(3+3*k)
    return None
def fetch(ids):
    for k in range(5):
        x=get(E+'efetch.fcgi?db=pubmed&retmode=xml&id='+','.join(ids))
        try: return ET.fromstring(x)
        except ET.ParseError: time.sleep(3+3*k)
for y in range(2026,1949,-1):
    for j in J:
        if time.time()-T0>LIM: print('time limit'); sys.exit()
        if db.execute('select 1 from done where ta=? and year=?',(j['ta'],y)).fetchone(): continue
        ids=ids_for(j['ta'],y)
        if ids is None: continue
        have={r[0] for r in db.execute('select pmid from art where journal=? and year=?',(j['name'],y))}
        ids=[i for i in ids if i not in have]; ok=True
        for s in range(0,len(ids),200):
            root=fetch(ids[s:s+200])
            if root is None: ok=False; continue
            for a in root.findall('PubmedArticle'):
                doi=next((e.text for e in a.findall('.//ArticleIdList/ArticleId') if e.get('IdType')=='doi'),'')
                ab=' '.join(((t.get('Label')+': ') if t.get('Label') else '')+''.join(t.itertext()) for t in a.findall('.//Abstract/AbstractText'))
                if not doi or len(ab)<300: continue
                title=''.join(a.find('.//ArticleTitle').itertext()).rstrip('.')
                ed=a.find(".//PubMedPubDate[@PubStatus='entrez']"); seen=''
                try: seen='%s-%02d-%02d'%(ed.findtext('Year'),int(ed.findtext('Month')),int(ed.findtext('Day')))
                except Exception: pass
                pt=';'.join(t.text for t in a.findall('.//PublicationType') if t.text!='Journal Article')
                db.execute('insert or ignore into art(pmid,doi,title,journal,year,seen,abstract,ptype) values(?,?,?,?,?,?,?,?)',(a.findtext('.//PMID'),doi.lower(),title,j['name'],y,seen,re.sub(r'\s+',' ',ab),pt))
            db.commit(); time.sleep(0.4)
        if ok: db.execute('insert or replace into done values(?,?,?)',(j['ta'],y,len(ids))); db.commit()
    print(y,db.execute('select count(*) from art').fetchone()[0],flush=True)
print('ALL DONE')
