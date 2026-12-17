import json,subprocess,urllib.parse,time,re
import xml.etree.ElementTree as ET
c=json.load(open('journals.json'))['core']
E='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
def get(u):
    for k in range(4):
        r=subprocess.run(['curl','-s','-m','60',u],capture_output=True,text=True).stdout
        if r: return r
        time.sleep(2)
    return ''
out=[];seen=set()
for j in c:
    q=urllib.parse.urlencode({'db':'pubmed','retmode':'json','retmax':40,'sort':'pub_date','datetype':'pdat','mindate':'2026/01/01','maxdate':'2026/12/16','term':'"%s"[ta] AND hasabstract AND (journal article[pt] OR review[pt]) NOT (erratum[pt] OR comment[pt] OR editorial[pt] OR retracted publication[pt])'%j['ta']})
    ids=[]
    for k in range(5):
        try: ids=json.loads(get(E+'esearch.fcgi?'+q))['esearchresult']['idlist']; break
        except Exception: time.sleep(3+3*k)
    ids=[i for i in ids if i not in seen][:25]
    if not ids: print('none',j['ta']); continue
    root=None
    for k in range(5):
        x=get(E+'efetch.fcgi?db=pubmed&retmode=xml&id='+','.join(ids))
        try: root=ET.fromstring(x); break
        except ET.ParseError: time.sleep(3+3*k)
    if root is None: print('FAILED',j['ta']); continue
    n=0
    for a in root.findall('PubmedArticle'):
        doi=next((e.text for e in a.findall('.//ArticleIdList/ArticleId') if e.get('IdType')=='doi'),'')
        ab=' '.join(((t.get('Label')+': ') if t.get('Label') else '')+''.join(t.itertext()) for t in a.findall('.//Abstract/AbstractText'))
        title=''.join(a.find('.//ArticleTitle').itertext()).rstrip('.')
        if not doi or len(ab)<300: continue
        ed=a.find(".//PubMedPubDate[@PubStatus='entrez']")
        d='-'.join('%02d'%int(ed.findtext(k)) if k!='Year' else ed.findtext(k) for k in('Year','Month','Day'))
        pt=';'.join(t.text for t in a.findall('.//PublicationType') if t.text!='Journal Article')
        out.append(dict(doi=doi.lower(),title=title,journal=j['name'],seen=d,abstract=re.sub(r'\s+',' ',ab),ptype=pt)); seen.add(a.findtext('.//PMID')); n+=1
    print(j['ta'],n); time.sleep(0.8)
import random; random.seed(5)
if len(out)>500:
    by={}
    for o in out: by.setdefault(o['journal'],[]).append(o)
    out=[]; k=0
    while len(out)<500:
        for jn in list(by):
            if by[jn] and len(out)<500: out.append(by[jn].pop(0))
        if not any(by.values()): break
json.dump(out,open('batch500.json','w'),ensure_ascii=False)
print(len(out))
