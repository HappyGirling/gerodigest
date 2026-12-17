import sqlite3, json, csv, sys
db=sqlite3.connect('harvest.db')
s={x['doi'].lower():x for x in json.load(open('summaries-batch500.json'))}
rows=db.execute("select pmid,doi,title,journal,year,seen,ptype,result,relevant,kind,score from art").fetchall()
import os; os.makedirs('/home/claude/gerodigest/data',exist_ok=True)
w=csv.writer(open('/home/claude/gerodigest/data/articles.csv','w',newline='',encoding='utf-8'))
w.writerow(['pmid','doi','title','journal','year','date','type','result','relevant','kind','score'])
n=0
for r in rows:
    r=list(r); x=s.get((r[1] or '').lower())
    if x: r[7],r[8],r[9],r[10]=x['result'],int(bool(x['relevant'])),x['kind'],x['score']; n+=1
    w.writerow(r)
print(len(rows),'rows; matched summaries',n)
