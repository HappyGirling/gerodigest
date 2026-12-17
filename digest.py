#!/usr/bin/env python3
"""Gerophysics digest: collect new ageing-biology papers, summarise each in one sentence,
build daily / weekly / monthly / yearly issues.
  digest.py collect  [YYYY-MM-DD]   fetch papers first seen on that day (default: yesterday, UTC)
  digest.py summarize               one-sentence result + relevance + score via Claude API (needs ANTHROPIC_API_KEY)
  digest.py pending  [YYYY-MM-DD]   dump papers without a summary as JSON (for manual / external summarising)
  digest.py load     FILE.json      load summaries: [{doi, relevant, result, kind, score}]
  digest.py build daily|weekly|monthly|yearly [YYYY-MM-DD]   write out/<period>/<label>.html + .json
"""
import sys, os, json, re, sqlite3, html, time, datetime as dt, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'journals.json')))
DB = sqlite3.connect(os.path.join(HERE, 'digest.db')); DB.row_factory = sqlite3.Row
DB.execute('''create table if not exists a(doi text primary key, title text, journal text, seen text, abstract text,
 ptype text, origin text, relevant int, result text, kind text, score int)''')
SKIP = re.compile(r'^(author )?correction|^corrigendum|^erratum|^retraction|^editorial|^expression of concern|^issue information|^reply to|^response to|^publisher', re.I)
KINDS = [('human', 'Human studies'), ('animal', 'Animal models'), ('cell', 'Cells and molecular mechanisms'),
         ('theory', 'Theory, models and methods'), ('review', 'Reviews and perspectives')]

def get(url, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'GerophysicsDigest/0.1 (mailto:%s)' % CFG['mailto']})
            return urllib.request.urlopen(req, timeout=60).read()
        except Exception as e:
            err = e
            if getattr(e, 'code', 0) in (400, 404): break
            time.sleep(2 + 3 * k)
    print('  ! failed:', url[:90], err, file=sys.stderr); return b''

def clean(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()

def upsert(doi, title, journal, seen, abstract, ptype, origin):
    doi = (doi or '').lower().strip()
    if not doi or not title or SKIP.search(title): return
    r = DB.execute('select abstract from a where doi=?', (doi,)).fetchone()
    if r is None:
        DB.execute('insert into a(doi,title,journal,seen,abstract,ptype,origin) values(?,?,?,?,?,?,?)',
                   (doi, title, journal, seen, abstract, ptype, origin))
    elif abstract and not r['abstract']:           # a later source brought the abstract
        DB.execute('update a set abstract=?, ptype=coalesce(nullif(?,""),ptype) where doi=?', (abstract, ptype, doi))

def crossref(day):
    for j in CFG['core']:
        u = ('https://api.crossref.org/journals/%s/works?filter=from-created-date:%s,until-created-date:%s,type:journal-article'
             '&rows=200&select=DOI,title,abstract&mailto=%s') % (j['issn'], day, day, CFG['mailto'])
        try: items = json.loads(get(u) or b'{}').get('message', {}).get('items', [])
        except ValueError: items = []
        for it in items:
            upsert(it.get('DOI'), clean((it.get('title') or [''])[0]), j['name'], day, clean(it.get('abstract', '')), '', 'core')
        time.sleep(1)

def pubmed(term, day, origin, names):
    d = day.replace('-', '/'); E = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
    q = urllib.parse.urlencode({'db': 'pubmed', 'retmode': 'json', 'retmax': 500, 'datetype': 'edat', 'mindate': d, 'maxdate': d, 'term': term})
    try: ids = json.loads(get(E + 'esearch.fcgi?' + q, ) or b'{}')['esearchresult']['idlist']
    except (KeyError, ValueError): ids = []
    for i in range(0, len(ids), 150):
        x = get(E + 'efetch.fcgi?db=pubmed&retmode=xml&id=' + ','.join(ids[i:i + 150]))
        if not x: continue
        for art in ET.fromstring(x).findall('PubmedArticle'):
            doi = next((e.text for e in art.findall('.//ArticleIdList/ArticleId') if e.get('IdType') == 'doi'), '')
            ta = art.findtext('.//MedlineTA') or ''
            ab = ' '.join(((t.get('Label') + ': ') if t.get('Label') else '') + ''.join(t.itertext()) for t in art.findall('.//Abstract/AbstractText'))
            pt = ';'.join(t.text for t in art.findall('.//PublicationType') if t.text != 'Journal Article')
            if re.search(r'Erratum|Retraction|Comment|Editorial|News|Letter', pt): continue
            upsert(doi, clean(''.join(art.find('.//ArticleTitle').itertext())).rstrip('.'), names.get(ta, art.findtext('.//Journal/Title') or ta), day, clean(ab), pt, origin)
        time.sleep(0.4)

def collect(day):
    crossref(day)
    names = {j['ta']: j['name'] for j in CFG['core']}
    pubmed(' OR '.join('"%s"[ta]' % j['ta'] for j in CFG['core']), day, 'core', names)
    pubmed('(%s) AND (%s)' % (' OR '.join('"%s"[ta]' % t for t in CFG['general_ta']), CFG['general_keywords']), day, 'general', {})
    DB.commit()
    n = DB.execute('select count(*), sum(abstract<>"") from a where seen=?', (day,)).fetchone()
    print('%s: %d papers, %d with abstract' % (day, n[0], n[1] or 0))

PROMPT = '''You write entries for a daily digest of ageing-biology research. For the paper below return ONLY a JSON object:
{"relevant": true|false,  // is it about the biology of ageing, longevity, senescence or interventions in ageing?
 "result": "...",         // ONE sentence, max 40 words, in your own words: the main finding with the key number, species/model and direction of effect. For reviews: the main claim.
 "kind": "human|animal|cell|theory|review",
 "score": 1-5}            // importance for the field: 5 = lifespan/healthspan result or major mechanism, 1 = incremental
Use only what the abstract states. Never invent numbers.
Journal: %s
Title: %s
Abstract: %s'''

def summarize():
    key = os.environ.get('ANTHROPIC_API_KEY')
    if not key: sys.exit('Set ANTHROPIC_API_KEY, or use "pending" + "load".')
    model = os.environ.get('DIGEST_MODEL', 'claude-haiku-4-5')
    for r in DB.execute('select * from a where result is null and abstract<>""').fetchall():
        body = json.dumps({'model': model, 'max_tokens': 300, 'messages': [{'role': 'user', 'content': PROMPT % (r['journal'], r['title'], r['abstract'][:6000])}]}).encode()
        req = urllib.request.Request('https://api.anthropic.com/v1/messages', body, {'x-api-key': key, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'})
        try:
            txt = json.loads(urllib.request.urlopen(req, timeout=90).read())['content'][0]['text']
            o = json.loads(re.search(r'\{.*\}', txt, re.S).group(0))
            DB.execute('update a set relevant=?, result=?, kind=?, score=? where doi=?', (int(bool(o['relevant'])), o['result'], o['kind'], int(o['score']), r['doi'])); DB.commit()
        except Exception as e: print('  ! %s: %s' % (r['doi'], e), file=sys.stderr)

def span(period, day):
    d = dt.date.fromisoformat(day)
    if period == 'daily': return d, d, day
    if period == 'weekly':
        a = d - dt.timedelta(days=d.weekday()); return a, a + dt.timedelta(days=6), '%d-W%02d' % d.isocalendar()[:2]
    if period == 'monthly':
        a = d.replace(day=1); b = (a + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1); return a, b, d.strftime('%Y-%m')
    return dt.date(d.year, 1, 1), dt.date(d.year, 12, 31), str(d.year)

def build(period, day):
    a, b, label = span(period, day)
    rows = DB.execute('select * from a where seen between ? and ? and relevant=1 and result is not null', (a.isoformat(), b.isoformat())).fetchall()
    total = len(rows)
    if period != 'daily':
        rows = sorted(rows, key=lambda r: (-(r['score'] or 0), r['seen']))[:CFG[period + '_top']]
    waiting = DB.execute('select count(*) from a where seen between ? and ? and result is null', (a.isoformat(), b.isoformat())).fetchone()[0]
    title = 'Gerophysics %s Digest: %s' % (period.capitalize(), label if period != 'daily' else d_long(a))
    h = ['<!doctype html><meta charset="utf-8"><title>%s</title>' % title,
         '<style>body{font:16px/1.5 Georgia,serif;max-width:760px;margin:40px auto;padding:0 16px;color:#222}h1{font-size:26px}h2{font-size:18px;margin-top:32px;border-bottom:1px solid #ccc}'
         'li{margin:0 0 14px}.t{font-weight:bold}.m{color:#666;font-size:14px}a{color:#135}</style>',
         '<h1>%s</h1><p class="m">%s to %s. %d papers%s. Each entry gives the title and the main result in one sentence; follow the DOI for the paper.</p>'
         % (html.escape(title), a, b, len(rows), '' if period == 'daily' else ' selected from %d' % total)]
    for k, name in KINDS:
        part = sorted([r for r in rows if (r['kind'] or 'cell') == k], key=lambda r: -(r['score'] or 0))
        if not part: continue
        h.append('<h2>%s</h2><ol>' % name)
        for r in part:
            h.append('<li><span class="t">%s</span><br>%s<br><span class="m">%s · <a href="https://doi.org/%s">doi:%s</a></span></li>'
                     % (html.escape(r['title']), html.escape(r['result']), html.escape(r['journal']), r['doi'], r['doi']))
        h.append('</ol>')
    out = os.path.join(HERE, 'out', period); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, label + '.html'), 'w').write('\n'.join(h))
    json.dump([dict(r) for r in rows], open(os.path.join(out, label + '.json'), 'w'), ensure_ascii=False, indent=1)
    print('%s %s: %d entries (of %d relevant), %d still without summary' % (period, label, len(rows), total, waiting))

def d_long(d): return d.strftime('%-d %B %Y')

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    yday = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)).isoformat()
    if cmd == 'collect': collect(sys.argv[2] if len(sys.argv) > 2 else yday)
    elif cmd == 'summarize': summarize()
    elif cmd == 'pending':
        q = 'select doi,journal,title,abstract,origin from a where result is null' + (' and seen=?' if len(sys.argv) > 2 else '')
        print(json.dumps([dict(r) for r in DB.execute(q, sys.argv[2:3]).fetchall()], ensure_ascii=False, indent=1))
    elif cmd == 'load':
        for o in json.load(open(sys.argv[2])):
            DB.execute('update a set relevant=?, result=?, kind=?, score=? where doi=?', (int(bool(o['relevant'])), o.get('result'), o.get('kind'), o.get('score'), o['doi'].lower()))
        DB.commit()
    elif cmd == 'build': build(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else yday)
    else: print(__doc__)
