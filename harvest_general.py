"""Harvest PubMed articles about ageing from 35 general high-level journals (keyword-filtered). Resumable. Usage: python3 harvest_general.py [max_seconds]"""
import json,subprocess,urllib.parse,time,re,sqlite3,sys
import xml.etree.ElementTree as ET
T0=time.time(); LIM=float(sys.argv[1]) if len(sys.argv)>1 else 3000
C=json.load(open('journals.json')); TAS=C['general_ta']; KW=C['general_keywords']
E='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
db=sqlite3.connect('harvest.db')
def post(ep,data):
    for k in range(5):
        r=subprocess.run(['curl','-s','-m','90','-X','POST',E+ep,'--data-urlencode','x=1']+sum([['--data-urlencode',f'{a}={b}'] for a,b in data.items()],[]),capture_output=True,text=True).stdout
        if r and not r.lstrip().startswith('<!DOCTYPE') and 'error' not in r[:200].lower(): return r
        time.sleep(2+2*k)
    return ''
def ids_for(ta,y0,y1):
    t='"%s"[ta] AND (%s) AND hasabstract AND (journal article[pt] OR review[pt]) NOT (erratum[pt] OR comment[pt] OR editorial[pt] OR retracted publication[pt])'%(ta,KW)
    for k in range(5):
        try: return json.loads(post('esearch.fcgi',{'db':'pubmed','retmode':'json','retmax':10000,'datetype':'pdat','mindate':y0,'maxdate':y1,'term':t}))['esearchresult']['idlist']
        except Exception: time.sleep(3+3*k)
    return None
def fetch(ids):
    for k in range(5):
        x=post('efetch.fcgi',{'db':'pubmed','retmode':'xml','id':','.join(ids)})
        try: return ET.fromstring(x)
        except ET.ParseError: time.sleep(3+3*k)
for y0 in range(2026,1974,-5):
    y0=max(y0-4,1975) if False else y0
    lo=max(y0-4,1975); hi=y0
    for ta in TAS:
        if time.time()-T0>LIM: print('time limit'); sys.exit()
        key='G:'+ta
        if db.execute('select 1 from done where ta=? and year=?',(key,hi)).fetchone(): continue
        ids=ids_for(ta,lo,hi)
        if ids is None: continue
        have={r[0] for r in db.execute('select pmid from art')} if False else set()
        ids=[i for i in ids if not db.execute('select 1 from art where pmid=?',(i,)).fetchone()]; ok=True
        for s in range(0,len(ids),150):
            root=fetch(ids[s:s+150])
            if root is None: ok=False; continue
            for a in root.findall('PubmedArticle'):
                doi=next((e.text for e in a.findall('.//ArticleIdList/ArticleId') if e.get('IdType')=='doi'),'')
                ab=' '.join(((t.get('Label')+': ') if t.get('Label') else '')+''.join(t.itertext()) for t in a.findall('.//Abstract/AbstractText'))
                if not doi or len(ab)<300: continue
                title=''.join(a.find('.//ArticleTitle').itertext()).rstrip('.')
                ed=a.find(".//PubMedPubDate[@PubStatus='entrez']"); seen=''
                try: seen='%s-%02d-%02d'%(ed.findtext('Year'),int(ed.findtext('Month')),int(ed.findtext('Day')))
                except Exception: pass
                try: yr=int(a.findtext('.//JournalIssue/PubDate/Year') or a.findtext('.//ArticleDate/Year') or seen[:4])
                except Exception: yr=hi
                jn=a.findtext('.//Journal/Title') or ta
                pt=';'.join(t.text for t in a.findall('.//PublicationType') if t.text!='Journal Article')
                db.execute('insert or ignore into art(pmid,doi,title,journal,year,seen,abstract,ptype) values(?,?,?,?,?,?,?,?)',(a.findtext('.//PMID'),doi.lower(),title,jn,yr,seen,re.sub(r'\s+',' ',ab),pt))
            db.commit(); time.sleep(0.4)
        if ok: db.execute('insert or replace into done values(?,?,?)',(key,hi,len(ids))); db.commit()
    print(hi,db.execute('select count(*) from art').fetchone()[0],flush=True)
print('ALL DONE')
