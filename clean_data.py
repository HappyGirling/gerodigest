"""One-off/periodic cleaning of data/articles.csv:
- two PMIDs with the same DOI and (near-)identical titles = the same article twice -> keep one;
- same DOI but clearly different titles = PubMed carries a wrong DOI on one record -> blank the DOI (site links to PubMed);
- publication year later than the entry date's year (ahead-of-print quirk) -> use the entry year."""
import csv,collections,difflib
rows=list(csv.reader(open('data/articles.csv'))); H,R=rows[0],rows[1:]
ix={h:i for i,h in enumerate(H)}
g=collections.defaultdict(list)
for k,r in enumerate(R):
    if r[ix['doi']]: g[r[ix['doi']].lower()].append(k)
drop=set();blank=0
for doi,ks in g.items():
    if len(ks)<2: continue
    keep=[ks[0]]
    for k in ks[1:]:
        t=R[k][ix['title']].lower()
        if any(difflib.SequenceMatcher(None,t,R[j][ix['title']].lower()).ratio()>0.85 for j in keep):
            # same article: keep the on-topic / earlier one
            j=next(j for j in keep if difflib.SequenceMatcher(None,t,R[j][ix['title']].lower()).ratio()>0.85)
            if R[k][ix['relevant']]=='1' and R[j][ix['relevant']]!='1': drop.add(j);keep[keep.index(j)]=k
            else: drop.add(k)
        else: keep.append(k)
    if len(keep)>1:
        for k in keep: R[k][ix['doi']]='';blank+=1
fixed=0
for r in R:
    d=r[ix['date']][:4]
    if d.isdigit() and r[ix['year']].isdigit() and int(r[ix['year']])>int(d)+0 and int(r[ix['year']])>2026: r[ix['year']]=d;fixed+=1
R=[r for k,r in enumerate(R) if k not in drop]
csv.writer(open('data/articles.csv','w',newline='')).writerows([H]+R)
print('dropped same-article duplicates',len(drop),'blanked wrong DOIs',blank,'year fixed',fixed,'rows',len(R))
