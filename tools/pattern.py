"""Exam pattern from old papers (PYQ) -> pattern.json (bundled with the app).
For every exam that has old papers: recency-weighted share of each subject, and inside each subject
the share of topics (tp), subtopics (st), question formats and difficulty levels.
The app uses it so Full Length and Topic-wise tests follow the real paper's pattern.
Run: python3 tools/pattern.py  (reads q-*.json + live/qpatch.json from the repo root)."""
import json, glob, collections, re, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = []
for f in sorted(glob.glob(os.path.join(R, 'q-*.json'))):
    Q += json.load(open(f, encoding='utf-8'))
try: Q += json.load(open(os.path.join(R, 'live', 'qpatch.json'), encoding='utf-8')).get('upd', [])
except Exception: pass
def paper(q): return q.get('paper') or (('MPPSC प्रारंभिक %s' % q['year']) if q.get('src') == 'MPPSC/MPSFS PYQ' and q.get('year') else None)
def exams(q):
    l = q.get('exams') or (['MPPSC', 'MPSFS'] if q.get('src') == 'MPPSC/MPSFS PYQ' else [])
    if 'ASI' in l and re.search(r'उप[- ]?निरीक्षक', q.get('paper') or ''): l = ['SI' if k == 'ASI' else k for k in l]   # SI paper -> SI (same as examsOf in the app)
    return l
# question format (same rules as fmtOf() in index.html)
FMT = [('assert', r'अभिकथन|कारण\s*\(R\)|Assertion', re.I), ('match', r'सुमेलित|सुमेल|मिलान|सूची[- ]?I|List[- ]?I|Match', re.I),
       ('order', r'सही क्रम|कालानुक्रम|क्रम में|ascending|descending|chronolog|correct order|सही अनुक्रम', re.I),
       ('stmt', r'कथन|statement', re.I), ('neg', r'सही नहीं|असत्य|गलत है|नहीं है\?|NOT|incorrect|not correct', 0),
       ('num', r'^\s*[\d₹(]|\d+\s*[%×x÷+\-=]\s*\d|ज्ञात कीजिए|मान क्या|find the|what is the value|औसत|लाभ|ब्याज|अनुपात|प्रतिशत', re.I)]
def fmt(q):
    t = (q.get('q') or '') + ' ' + (q.get('qe') or '')
    for k, r, fl in FMT:
        if re.search(r, t, fl): return k
    return 'one'
SKIP = re.compile(r'अभियोजन')            # ADPO papers are mis-listed under MPPSC/MPSFS
LAM = 0.6                                # weight of a paper = 0.6 ^ (years older than the latest paper)
P = [q for q in Q if paper(q) and not q.get('cancelled')]
out = {}
for ex in sorted({e for q in P for e in exams(q)}):
    L = [q for q in P if ex in exams(q) and not (ex in ('MPPSC', 'MPSFS') and SKIP.search(paper(q)))]
    if len(L) < 80: continue
    byp = collections.defaultdict(list)
    for q in L: byp[paper(q)].append(q)
    ymax = max(int(q.get('year') or 0) for q in L)
    sub = collections.Counter(); tp = collections.defaultdict(collections.Counter); st = collections.Counter()
    fm = collections.defaultdict(collections.Counter); dd = collections.defaultdict(collections.Counter)
    W = 0; yrs = set()
    for p, ql in byp.items():
        y = int(ql[0].get('year') or ymax); yrs.add(y)
        w = LAM ** max(0, ymax - y) / len(ql)          # every paper counts as one paper, newer papers count more
        W += w * len(ql)
        for q in ql:
            s = q['sub']; sub[s] += w; tp[s][q.get('tp', '')] += w; st[s + '|' + q.get('st', '')] += w
            fm[s][fmt(q)] += w; dd[s][int(q.get('d') or 3)] += w
    r4 = lambda x: round(x, 4)
    out[ex] = {
        'papers': len(byp), 'q': len(L), 'per': round(len(L) / len(byp)), 'y0': min(yrs), 'y1': ymax,
        'sub': {k: r4(v / W) for k, v in sub.most_common() if v / W >= 0.004},
        'tp': {s: {k: r4(v / sum(c.values())) for k, v in c.most_common(20) if k and v / sum(c.values()) >= 0.01} for s, c in tp.items() if sum(c.values()) / W >= 0.01},
        'st': {k: round(v / W, 3) for k, v in st.most_common(90) if v / W >= 0.002},
        'f': {s: {k: round(v / sum(c.values()), 3) for k, v in c.most_common()} for s, c in fm.items() if sum(c.values()) / W >= 0.02},
        'd': {s: [round(c.get(i, 0) / sum(c.values()), 3) for i in range(1, 6)] for s, c in dd.items() if sum(c.values()) / W >= 0.02},
    }
json.dump(out, open(os.path.join(R, 'pattern.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('pattern.json:', len(out), 'exams', os.path.getsize(os.path.join(R, 'pattern.json')) // 1024, 'KB')
for ex, o in out.items():
    print(f"{ex:20s} {o['papers']:2d} papers {o['y0']}-{o['y1']}  " + ', '.join(f"{k} {round(v*100)}%" for k, v in list(o['sub'].items())[:8]))
