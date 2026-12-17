"""Daily step 1: find PubMed articles (last DAYS days) from the 26 core + 35 general ageing journals that are not yet in data/articles.csv.
Writes tmp/new.txt (trimmed abstracts for summarising) and tmp/new_meta.json. Usage: python3 daily_fetch.py [days=5]"""
import json,csv,subprocess,time,re,sys
import xml.etree.ElementTree as ET
DAYS=int(sys.argv[1]) if len(sys.argv)>1 else 5
C=json.load(open('journals.json')); E='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
have_p=set();have_d=set()
for r in csv.DictReader(open('data/articles.csv')): have_p.add(r['pmid']);have_d.add(r['doi'].lower())
def post(ep,data):
    args=['curl','-s','-m','90','-X','POST',E+ep]
    for a,b in data.items(): args+=['--data-urlencode',f'{a}={b}']
    for k in range(5):
        r=subprocess.run(args,capture_output=True,text=True).stdout
        if r and not r.lstrip().startswith('<!DOCTYPE') and 'error' not in r[:200].lower(): return r
        time.sleep(2+2*k)
    return ''
EXCL='NOT (erratum[pt] OR comment[pt] OR editorial[pt] OR retracted publication[pt])'
BASE='hasabstract AND (journal article[pt] OR review[pt])'
jobs=[('"%s"[ta] AND %s %s'%(j['ta'],BASE,EXCL),j['name']) for j in C['core']]
jobs+=[('"%s"[ta] AND (%s) AND %s %s'%(ta,C['general_keywords'],BASE,EXCL),None) for ta in C['general_ta']]
ids={}
fails=0
for term,name in jobs:
    try: l=json.loads(post('esearch.fcgi',{'db':'pubmed','retmode':'json','retmax':2000,'datetype':'edat','reldate':DAYS,'term':term}))['esearchresult']['idlist']
    except Exception: fails+=1; continue
    for i in l:
        if i not in have_p: ids[i]=name
if fails>len(jobs)//2: sys.exit('PubMed unreachable or failing: %d/%d queries failed'%(fails,len(jobs)))
new=[];L=list(ids)
for s in range(0,len(L),150):
    x=post('efetch.fcgi',{'db':'pubmed','retmode':'xml','id':','.join(L[s:s+150])})
    try: root=ET.fromstring(x)
    except ET.ParseError: continue
    for a in root.findall('PubmedArticle'):
        pm=a.findtext('.//PMID'); doi=next((e.text for e in a.findall('.//ArticleIdList/ArticleId') if e.get('IdType')=='doi'),'').lower()
        ab=re.sub(r'\s+',' ',' '.join(((t.get('Label')+': ') if t.get('Label') else '')+''.join(t.itertext()) for t in a.findall('.//Abstract/AbstractText')))
        if not doi or doi in have_d or len(ab)<300: continue
        title=''.join(a.find('.//ArticleTitle').itertext()).rstrip('.')
        ed=a.find(".//PubMedPubDate[@PubStatus='entrez']");seen=''
        try: seen='%s-%02d-%02d'%(ed.findtext('Year'),int(ed.findtext('Month')),int(ed.findtext('Day')))
        except Exception: pass
        try: yr=int(a.findtext('.//JournalIssue/PubDate/Year') or a.findtext('.//ArticleDate/Year') or seen[:4])
        except Exception: yr=int(seen[:4] or 0)
        jn=ids.get(pm) or a.findtext('.//Journal/Title') or ''
        pt=';'.join(t.text for t in a.findall('.//PublicationType') if t.text!='Journal Article')
        L=[]
        for au in a.findall('.//AuthorList/Author'):
            cn=au.findtext('CollectiveName')
            if cn: L.append(cn.strip()); continue
            ln=au.findtext('LastName') or ''; ini=au.findtext('Initials') or ''
            if ln: L.append((ln+' '+ini).strip())
        if len(L)>12: L=L[:10]+['…']+L[-1:]
        new.append({'authors':'; '.join(L),'pmid':pm,'doi':doi,'title':title,'journal':jn,'year':yr,'date':seen,'type':pt,'abstract':ab})
        have_d.add(doi)
import os;os.makedirs('tmp',exist_ok=True)
json.dump(new,open('tmp/new_meta.json','w'))
def trim(a):
    m=re.search(r'(RESULTS?|Results?)\s*:',a); s=a[m.start():] if m else a[len(a)//3:]
    return s[:900]
with open('tmp/new.txt','w') as f:
    for i,r in enumerate(new): f.write(f"[{i}] {r['journal'][:30]} | {r['title'][:150]} | {r['type'][:14]}\n    {trim(r['abstract'])}\n")
print('new articles:',len(new))
