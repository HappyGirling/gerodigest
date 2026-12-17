"""Fetch author lists from PubMed for every article in harvest.db (resumable). Stores table authors(pmid,authors) with '; '-separated 'Surname Initials'."""
import sqlite3,subprocess,time,sys
import xml.etree.ElementTree as ET
E='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi'
db=sqlite3.connect('harvest.db')
db.execute('create table if not exists authors(pmid text primary key,authors text)')
todo=[r[0] for r in db.execute('select pmid from art where pmid not in (select pmid from authors)')]
print('todo',len(todo),flush=True)
def fetch(ids):
    for k in range(5):
        r=subprocess.run(['curl','-s','-m','90','-X','POST',E,'--data-urlencode','db=pubmed','--data-urlencode','retmode=xml','--data-urlencode','id='+','.join(ids)],capture_output=True,text=True).stdout
        try: return ET.fromstring(r)
        except ET.ParseError: time.sleep(3+3*k)
T0=time.time()
for s in range(0,len(todo),200):
    ids=todo[s:s+200]; root=fetch(ids)
    if root is None: continue
    got={}
    for a in root.findall('PubmedArticle'):
        pm=a.findtext('.//PMID'); L=[]
        for au in a.findall('.//AuthorList/Author'):
            cn=au.findtext('CollectiveName')
            if cn: L.append(cn.strip()); continue
            ln=au.findtext('LastName') or ''; ini=au.findtext('Initials') or ''
            if ln: L.append((ln+' '+ini).strip())
        got[pm]=L
    for pm in ids:
        L=got.get(pm)
        if L is None: continue
        if len(L)>12: L=L[:10]+['…']+L[-1:]
        db.execute('insert or replace into authors values(?,?)',(pm,'; '.join(L)))
    db.commit(); time.sleep(0.35)
    if (s//200)%20==0: print(s,len(todo),int(time.time()-T0),flush=True)
print('ALL DONE',flush=True)
