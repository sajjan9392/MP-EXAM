"""Pariksha Sarthi — रोज़ की Analytics रिपोर्ट (एक पेज की फ़ोटो) निजी Telegram चैट पर।
GA4 Data API (property GA_PROPERTY) को FCM service account (Viewer) से पढ़ता है,
HTML बनाकर Chrome से PNG खींचता है और @ParikshaSarthiBot से TG_ADMIN को भेजता है।
MOCK=1 पर नकली डेटा से नमूना बनता है (कोई API/Telegram नहीं)। OUT= png का रास्ता।"""
import base64, datetime, json, os, sys, html as H
import requests

PROP = os.environ.get('GA_PROPERTY', '569791289')
TOKEN = os.environ.get('TG_TOKEN', '')
ADMIN = (os.environ.get('TG_ADMIN') or '').strip()
MOCK = os.environ.get('MOCK') == '1'
OUT = os.environ.get('OUT', 'ga_report.png')
HERE = os.path.dirname(os.path.abspath(__file__))

MODES = {'daily': 'आज का क्विज़', 'topic': 'टॉपिक टेस्ट', 'full': 'फुल लेंथ', 'pyq': 'पुराने पेपर',
         'ca': 'करंट अफेयर्स', 'group': 'ग्रुप टेस्ट', 'wrong': 'गलत प्रश्न', 'revision': 'रिवीज़न', 'bm': 'बुकमार्क'}
SCREENS = {'home': 'होम', 'exams': 'परीक्षा चुनें', 'testtype': 'टेस्ट का प्रकार', 'topics': 'टॉपिक सूची',
           'setup': 'टेस्ट सेटअप', 'quiz': 'प्रश्न हल करना', 'result': 'परिणाम', 'review': 'उत्तर देखें',
           'bookmarks': 'बुकमार्क', 'progress': 'मेरी प्रगति', 'ca': 'करंट अफेयर्स', 'leader': 'लीडरबोर्ड',
           'groups': 'ग्रुप टेस्ट', 'gcreate': 'ग्रुप बनाना', 'group': 'ग्रुप', 'grank': 'ग्रुप रैंक',
           'dashboard': 'प्रोफ़ाइल', 'allexams': 'सभी परीक्षाएँ', 'exam-pick': 'परीक्षा बदलें',
           'examinfo': 'Exam Info', 'onboard': 'शुरुआती परिचय', 'name-input': 'नाम डालना'}

# ---------------- data ----------------
def ga_client():
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    sa = json.loads(os.environ['SA'])
    c = service_account.Credentials.from_service_account_info(sa, scopes=['https://www.googleapis.com/auth/analytics.readonly'])
    c.refresh(Request())
    def run(body):
        r = requests.post(f'https://analyticsdata.googleapis.com/v1beta/properties/{PROP}:runReport',
                          headers={'Authorization': 'Bearer ' + c.token}, json=body, timeout=60)
        if r.status_code != 200:
            print('GA error', r.status_code, r.text[:300]); return None
        return r.json()
    def meta():
        return requests.get(f'https://analyticsdata.googleapis.com/v1beta/properties/{PROP}/metadata',
                            headers={'Authorization': 'Bearer ' + c.token}, timeout=60).json()
    run.meta = meta
    return run

def rows(res, nd):
    out = []
    for r in (res or {}).get('rows', []):
        d = [x.get('value', '') for x in r.get('dimensionValues', [])]
        m = [float(x.get('value') or 0) for x in r.get('metricValues', [])]
        out.append((d, m))
    return out

TODAY = os.environ.get('DAY') == 'today'
Y = {'startDate': 'today' if TODAY else 'yesterday', 'endDate': 'today' if TODAY else 'yesterday', 'name': 'y'}
P = {'startDate': 'yesterday' if TODAY else '2daysAgo', 'endDate': 'yesterday' if TODAY else '2daysAgo', 'name': 'p'}
EVS = ['quiz_start', 'quiz_finish', 'quiz_quit', 'group_create', 'group_join', 'group_test_add', 'select_exam']

def fetch():
    run = ga_client()
    D = {}
    try:
        from google.oauth2 import service_account
        md = run.meta()
        print('CUSTOM', [x['apiName'] for x in md.get('dimensions', []) if x['apiName'].startswith('custom')])
    except Exception as e: print('meta err', e)
    t = rows(run({'dateRanges': [Y, P], 'metrics': [{'name': n} for n in ('activeUsers', 'newUsers', 'sessions', 'userEngagementDuration')]}), 1)
    D['tot'] = {d[0]: m for d, m in t}
    t = rows(run({'dateRanges': [{'startDate': '12daysAgo' if TODAY else '13daysAgo', 'endDate': 'today' if TODAY else 'yesterday'}], 'dimensions': [{'name': 'date'}],
                  'metrics': [{'name': 'activeUsers'}, {'name': 'newUsers'}], 'orderBys': [{'dimension': {'dimensionName': 'date'}}]}), 1)
    D['days'] = [(d[0], m[0], m[1]) for d, m in t]
    t = rows(run({'dateRanges': [Y, P], 'dimensions': [{'name': 'eventName'}], 'metrics': [{'name': 'eventCount'}],
                  'dimensionFilter': {'filter': {'fieldName': 'eventName', 'inListFilter': {'values': EVS}}}}), 2)
    D['ev'] = {}
    for d, m in t: D['ev'].setdefault(d[1], {})[d[0]] = m[0]
    flt = lambda n: {'filter': {'fieldName': 'eventName', 'stringFilter': {'value': n}}}
    for key, dim in (('mode', 'customEvent:mode'), ('exam', 'customEvent:exam')):
        t = rows(run({'dateRanges': [Y], 'dimensions': [{'name': dim}], 'metrics': [{'name': 'eventCount'}],
                      'dimensionFilter': flt('quiz_start'), 'orderBys': [{'metric': {'metricName': 'eventCount'}, 'desc': True}], 'limit': 10}), 1)
        D[key] = [(d[0], m[0]) for d, m in t if d[0] not in ('(not set)', '')]
    t = rows(run({'dateRanges': [Y], 'dimensions': [{'name': 'customEvent:mode'}], 'metrics': [{'name': 'eventCount'}],
                  'dimensionFilter': flt('quiz_finish')}), 1)
    D['mode_fin'] = {d[0]: m[0] for d, m in t}
    t = rows(run({'dateRanges': [Y], 'dimensions': [{'name': 'unifiedScreenName'}], 'metrics': [{'name': 'screenPageViews'}],
                  'orderBys': [{'metric': {'metricName': 'screenPageViews'}, 'desc': True}], 'limit': 8}), 1)
    D['scr'] = [(d[0], m[0]) for d, m in t if d[0]]
    t = rows(run({'dateRanges': [Y], 'dimensions': [{'name': 'city'}], 'metrics': [{'name': 'activeUsers'}],
                  'orderBys': [{'metric': {'metricName': 'activeUsers'}, 'desc': True}], 'limit': 6}), 1)
    D['city'] = [(d[0], m[0]) for d, m in t]
    t = rows(run({'dateRanges': [Y], 'dimensions': [{'name': 'appVersion'}], 'metrics': [{'name': 'activeUsers'}],
                  'orderBys': [{'metric': {'metricName': 'activeUsers'}, 'desc': True}], 'limit': 4}), 1)
    D['ver'] = [(d[0], m[0]) for d, m in t]
    if not D['exam']:
        try: D['exam'], D['exsrc'] = lb_exams(), 'lb'
        except Exception as e: print('lb err', e)
    return D

EXNAME = {'MPPSC': 'MPPSC', 'MPSFS': 'MPSFS', 'Police_Constable': 'पुलिस आरक्षक', 'SI': 'SI', 'ASI': 'ASI',
          'Group_2_SG4': 'समूह-2 उप-समूह 4', 'Group_4': 'समूह-4', 'Jail_Prahari': 'जेल प्रहरी', 'Van_Rakshak': 'वनरक्षक',
          'Home_Guard': 'होमगार्ड', 'MP': 'सामान्य'}
def lb_exams():
    """लीडरबोर्ड से: इस सप्ताह किस परीक्षा के कितने छात्र रोज़ का क्विज़ दे रहे हैं (सभी वर्ज़न)।"""
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    import collections
    sa = json.loads(os.environ['SA'])
    c = service_account.Credentials.from_service_account_info(sa, scopes=['https://www.googleapis.com/auth/datastore']); c.refresh(Request())
    Hd = {'Authorization': 'Bearer ' + c.token}
    B = f"https://firestore.googleapis.com/v1/projects/{sa['project_id']}/databases/(default)/documents"
    ist = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)
    day = ist.date() - datetime.timedelta(days=0 if TODAY else 1)
    wk = (day - datetime.timedelta(days=day.weekday())).isoformat()
    cnt = collections.Counter(); tok = None; boards = []
    while True:
        r = requests.get(f'{B}/lb', headers=Hd, params={'pageSize': 300, 'showMissing': 'true', 'mask.fieldPaths': 'x', **({'pageToken': tok} if tok else {})}).json()
        boards += [d['name'].split('/')[-1] for d in r.get('documents', [])]; tok = r.get('nextPageToken')
        if not tok: break
    for b in boards:
        if not b.startswith('D-' + wk + '-'): continue
        ex = b[13:]; tok = None
        while True:
            r = requests.get(f'{B}/lb/{b}/u', headers=Hd, params={'pageSize': 300, 'mask.fieldPaths': 'pts', **({'pageToken': tok} if tok else {})}).json()
            cnt[EXNAME.get(ex, ex.replace('_', ' '))] += len(r.get('documents', [])); tok = r.get('nextPageToken')
            if not tok: break
    return [(k, v) for k, v in cnt.most_common(6) if v]

def mock():
    import random
    random.seed(7)
    base = datetime.date.today() - datetime.timedelta(days=14)
    days, a = [], 160
    for i in range(14):
        a = int(a * random.uniform(0.95, 1.12)); days.append(((base + datetime.timedelta(days=i)).strftime('%Y%m%d'), a, int(a * .18)))
    return {'tot': {'y': [days[-1][1], days[-1][2], 412, days[-1][1] * 760], 'p': [days[-2][1], days[-2][2], 380, days[-2][1] * 700]},
            'days': days,
            'ev': {'y': {'quiz_start': 640, 'quiz_finish': 455, 'quiz_quit': 120, 'group_create': 4, 'group_join': 23, 'group_test_add': 6},
                   'p': {'quiz_start': 590, 'quiz_finish': 402, 'quiz_quit': 131, 'group_create': 2, 'group_join': 11}},
            'mode': [('daily', 210), ('topic', 160), ('ca', 104), ('full', 71), ('pyq', 52), ('group', 28), ('wrong', 15)],
            'mode_fin': {'daily': 182, 'topic': 109, 'ca': 90, 'full': 31, 'pyq': 25, 'group': 24, 'wrong': 12},
            'exam': [('Patwari', 150), ('MPPSC', 122), ('Police', 98), ('SI', 61), ('Group 4', 44)],
            'scr': [('quiz', 2900), ('home', 1310), ('result', 640), ('ca', 410), ('topics', 330), ('leader', 190), ('dashboard', 150), ('groups', 96)],
            'city': [('Indore', 41), ('Bhopal', 33), ('Ratlam', 22), ('Gwalior', 19), ('Jabalpur', 15), ('Ujjain', 12)],
            'ver': [('1.1.2', 121), ('1.1.1', 70), ('1.1.0', 21)]}

# ---------------- render ----------------
def f(n): return f'{int(round(n)):,}'
def delta(a, b, inv=False):
    if not b: return '<span class="d n">नया</span>' if a else ''
    p = (a - b) / b * 100
    cls = 'u' if p >= 0.5 else ('dn' if p <= -0.5 else 'n')
    arr = '▲' if cls == 'u' else ('▼' if cls == 'dn' else '•')
    if inv and cls != 'n': cls = 'dn' if cls == 'u' else 'u'
    return f'<span class="d {cls}">{arr} {abs(p):.0f}%</span>'
def esc(s): return H.escape(str(s))

def bars(items, color, label=lambda k: k, extra=None):
    if not items: return '<div class="empty">अभी डेटा नहीं</div>'
    mx = max(v for _, v in items) or 1
    out = []
    for k, v in items:
        e = extra(k, v) if extra else ''
        out.append(f'<div class="br"><div class="bl">{esc(label(k))}</div><div class="bt"><i style="width:{v / mx * 100:.1f}%;background:{color}"></i></div><div class="bv">{f(v)}{e}</div></div>')
    return ''.join(out)

def chart(days):
    if len(days) < 2: return '<div class="empty">ग्राफ़ के लिए कम से कम 2 दिन का डेटा चाहिए</div>'
    W, Hh, L, R, T, B = 960, 250, 40, 16, 18, 34
    mx = max(d[1] for d in days) or 1
    step = 10 ** max(0, len(str(int(mx))) - 1)
    top = ((int(mx) // step) + 1) * step
    x = lambda i: L + i * (W - L - R) / (len(days) - 1)
    y = lambda v: T + (1 - v / top) * (Hh - T - B)
    g = ''.join(f'<line x1="{L}" x2="{W - R}" y1="{y(top * k / 4):.1f}" y2="{y(top * k / 4):.1f}" class="gl"/><text x="{L - 6}" y="{y(top * k / 4) + 4:.1f}" class="ax" text-anchor="end">{f(top * k / 4)}</text>' for k in range(5))
    pa = ' '.join(f'{x(i):.1f},{y(d[1]):.1f}' for i, d in enumerate(days))
    pn = ' '.join(f'{x(i):.1f},{y(d[2]):.1f}' for i, d in enumerate(days))
    area = f'{L},{y(0):.1f} {pa} {x(len(days) - 1):.1f},{y(0):.1f}'
    lab = ''.join(f'<text x="{x(i):.1f}" y="{Hh - 10}" class="ax" text-anchor="middle">{d[0][6:]}/{d[0][4:6]}</text>' for i, d in enumerate(days) if i % 2 == (len(days) - 1) % 2)
    last = days[-1]
    return (f'<svg viewBox="0 0 {W} {Hh}" width="100%">{g}<polygon points="{area}" class="ar"/>'
            f'<polyline points="{pa}" class="la"/><polyline points="{pn}" class="ln"/>'
            f'<circle cx="{x(len(days) - 1):.1f}" cy="{y(last[1]):.1f}" r="6" class="dt"/>{lab}</svg>')

def render(D):
    font = lambda w: base64.b64encode(open(os.path.join(HERE, 'fonts', f'Mukta-{w}.ttf'), 'rb').read()).decode()
    ist = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=5.5)
    yday = ist if TODAY else (ist - datetime.timedelta(days=1))
    MON = ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्टूबर', 'नवंबर', 'दिसंबर']
    DAY = ['सोमवार', 'मंगलवार', 'बुधवार', 'गुरुवार', 'शुक्रवार', 'शनिवार', 'रविवार']
    dstr = f'{DAY[yday.weekday()]}, {yday.day} {MON[yday.month - 1]} {yday.year}'
    ty, tp = D['tot'].get('y', [0, 0, 0, 0]), D['tot'].get('p', [0, 0, 0, 0])
    ey, ep = D['ev'].get('y', {}), D['ev'].get('p', {})
    st, fi, qu = ey.get('quiz_start', 0), ey.get('quiz_finish', 0), ey.get('quiz_quit', 0)
    comp = fi / st * 100 if st else 0
    mins = ty[3] / ty[0] / 60 if ty[0] else 0
    minp = tp[3] / tp[0] / 60 if tp[0] else 0
    wk = D['days'][-7:]; pw = D['days'][-14:-7]
    wsum, psum = sum(d[1] for d in wk), sum(d[1] for d in pw)

    def fin_extra(k, v):
        fn = D.get('mode_fin', {}).get(k)
        return f'<small>{fn / v * 100:.0f}% पूरे</small>' if fn is not None and v else ''
    # one-line takeaways
    tips = []
    if D['mode']:
        k, v = D['mode'][0]; tips.append(f'सबसे ज़्यादा चला: <b>{esc(MODES.get(k, k))}</b> ({f(v)} टेस्ट)')
    low = [(k, D['mode_fin'].get(k, 0) / v) for k, v in D['mode'] if v >= 20 and k in D.get('mode_fin', {})]
    if low:
        k, r = min(low, key=lambda z: z[1])
        if r < .6: tips.append(f'<b>{esc(MODES.get(k, k))}</b> में {100 - r * 100:.0f}% छात्र बीच में छोड़ रहे हैं')
    if ey.get('group_join'): tips.append(f'ग्रुप टेस्ट: {f(ey.get("group_create", 0))} नए ग्रुप, {f(ey["group_join"])} छात्र जुड़े')
    if D['ver']: tips.append(f'नया संस्करण {esc(D["ver"][0][0])}: {f(D["ver"][0][1])} users')

    kpi = lambda lab, val, dl, sub='': f'<div class="k"><div class="kl">{lab}</div><div class="kv">{val}</div><div class="ks">{dl}{sub}</div></div>'
    body = f'''
<header><div><div class="ey">परीक्षा सारथी • रोज़ की रिपोर्ट</div><h1>{dstr}</h1></div><div class="logo">PS</div></header>
<section class="kpis">
 {kpi('सक्रिय छात्र', f(ty[0]), delta(ty[0], tp[0]), ' पिछले दिन से')}
 {kpi('नए छात्र', f(ty[1]), delta(ty[1], tp[1]))}
 {kpi('टेस्ट शुरू', f(st), delta(st, ep.get('quiz_start', 0)))}
 {kpi('टेस्ट पूरे', f(fi), f'<span class="d n">{comp:.0f}% पूरे हुए</span>')}
</section>
<section class="kpis k3">
 {kpi('बीच में छोड़े', f(qu), delta(qu, ep.get('quiz_quit', 0), True))}
 {kpi('औसत समय / छात्र', f'{mins:.1f} मिनट', delta(mins, minp))}
 {kpi('7 दिन के सक्रिय (जोड़)', f(wsum), delta(wsum, psum) + (' पिछले सप्ताह से' if psum else ''))}
</section>
<section class="card"><h2>पिछले 14 दिन <span class="lg"><i class="sa"></i>सक्रिय <i class="sn"></i>नए</span></h2>{chart(D['days'])}</section>
<div class="two">
 <section class="card"><h2>कौनसा टेस्ट कितना चला</h2>{bars(D['mode'], 'var(--a)', lambda k: MODES.get(k, k), fin_extra)}</section>
 <section class="card"><h2>टॉप परीक्षाएँ{' <small>(इस सप्ताह, लीडरबोर्ड से)</small>' if D.get('exsrc') else ''}</h2>{bars(D['exam'][:6], 'var(--b)')}</section>
</div>
<div class="two">
 <section class="card"><h2>ऐप में कहाँ समय गया <small>(स्क्रीन खुलने की संख्या)</small></h2>{bars(D['scr'], 'var(--c)', lambda k: SCREENS.get(k, k))}</section>
 <section class="card"><h2>शहर</h2>{bars(D['city'], 'var(--d)')}</section>
</div>
<section class="card tips"><h2>{'आज' if TODAY else 'कल'} की मुख्य बातें</h2><ul>{''.join(f'<li>{t}</li>' for t in tips) or '<li>अभी पर्याप्त डेटा नहीं है</li>'}</ul></section>
<footer>स्रोत: Google Analytics (Firebase) • {'⚠ नमूना — नकली आँकड़े' if MOCK else (f'आज {ist:%H:%M} बजे तक का डेटा (अधूरा दिन)' if TODAY else 'कल 12 बजे रात तक का डेटा')}</footer>'''
    css = f'''@font-face{{font-family:M;font-weight:700;src:url(data:font/ttf;base64,{font(700)})}}
@font-face{{font-family:M;font-weight:800;src:url(data:font/ttf;base64,{font(800)})}}
:root{{--bg:#f4f1ea;--card:#fff;--ink:#1d2a44;--mut:#6b7385;--line:#e7e2d6;--a:#1f3c88;--b:#c8962e;--c:#2f7d6b;--d:#a2496b;--up:#1e8a4c;--dn:#c0392b}}
*{{box-sizing:border-box;margin:0}}body{{width:1080px;background:var(--bg);color:var(--ink);font-family:M,sans-serif;font-weight:700;padding:44px 44px 30px}}
header{{display:flex;justify-content:space-between;align-items:center;background:var(--a);color:#fff;border-radius:26px;padding:30px 36px;margin-bottom:22px}}
.ey{{font-size:22px;color:#e9c97a;letter-spacing:.5px}}h1{{font-size:44px;font-weight:800;line-height:1.15}}
.logo{{width:84px;height:84px;border-radius:50%;background:#e9c97a;color:var(--a);display:grid;place-items:center;font-size:34px;font-weight:800}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:14px}}.k3{{grid-template-columns:repeat(3,1fr)}}
.k{{background:var(--card);border-radius:20px;padding:18px 20px;border:1px solid var(--line)}}.kl{{font-size:20px;color:var(--mut)}}
.kv{{font-size:46px;font-weight:800;line-height:1.1;font-variant-numeric:tabular-nums}}.ks{{font-size:18px;color:var(--mut)}}
.d{{font-weight:800}}.u{{color:var(--up)}}.dn{{color:var(--dn)}}.n{{color:var(--mut)}}
.card{{background:var(--card);border-radius:22px;padding:22px 24px;border:1px solid var(--line);margin-bottom:14px}}
h2{{font-size:25px;font-weight:800;margin-bottom:12px;display:flex;gap:12px;align-items:baseline}}h2 small{{font-size:17px;color:var(--mut)}}
.lg{{margin-left:auto;font-size:18px;color:var(--mut);display:flex;gap:6px;align-items:center}}.lg i{{display:inline-block;width:22px;height:6px;border-radius:3px;margin-left:10px}}
.sa{{background:var(--a)}}.sn{{background:var(--b)}}
.gl{{stroke:var(--line);stroke-width:1.5}}.ax{{fill:var(--mut);font-size:16px;font-family:M}}.ar{{fill:var(--a);opacity:.08}}
.la{{fill:none;stroke:var(--a);stroke-width:4;stroke-linejoin:round}}.ln{{fill:none;stroke:var(--b);stroke-width:3.5;stroke-linejoin:round}}.dt{{fill:var(--a)}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.two .card{{margin-bottom:14px}}
.br{{display:grid;grid-template-columns:150px 1fr auto;gap:10px;align-items:center;margin:9px 0;font-size:19px}}
.bl{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}.bt{{height:16px;background:#f0ece2;border-radius:8px;overflow:hidden}}.bt i{{display:block;height:100%;border-radius:8px}}
.bv{{text-align:right;font-weight:800;font-variant-numeric:tabular-nums;min-width:60px}}.bv small{{display:block;font-size:14px;color:var(--mut);font-weight:700}}
.tips ul{{padding-left:26px;font-size:21px;line-height:1.6}}.tips b{{color:var(--a)}}
.empty{{color:var(--mut);font-size:19px;padding:10px 0}}footer{{text-align:center;color:var(--mut);font-size:16px;margin-top:6px}}'''
    return f'<!doctype html><html lang="hi"><head><meta charset="utf-8"><style>{css}</style></head><body>{body}</body></html>', tips, dstr, ty, st, fi

def shot(page_html, out):
    from playwright.sync_api import sync_playwright
    p = os.path.abspath(out + '.html'); open(p, 'w', encoding='utf-8').write(page_html)
    with sync_playwright() as pw:
        kw = {'channel': 'chrome'} if os.environ.get('GITHUB_ACTIONS') else {}
        b = pw.chromium.launch(**kw)
        pg = b.new_page(viewport={'width': 1080, 'height': 1000}, device_scale_factor=1)
        pg.goto('file://' + p); pg.wait_for_timeout(400)
        pg.screenshot(path=out, full_page=True); b.close()

if __name__ == '__main__':
    D = mock() if MOCK else fetch()
    page, tips, dstr, ty, st, fi = render(D)
    shot(page, OUT)
    print('saved', OUT); print('DATA', json.dumps(D, ensure_ascii=False))
    if MOCK or not TOKEN: sys.exit(0)
    cap = f'📊 <b>परीक्षा सारथी • {dstr}</b>\n👥 सक्रिय {f(ty[0])} • 🆕 नए {f(ty[1])}\n📝 टेस्ट शुरू {f(st)} • ✅ पूरे {f(fi)}'
    with open(OUT, 'rb') as fh:
        r = requests.post(f'https://api.telegram.org/bot{TOKEN}/sendDocument' if os.environ.get('AS_FILE') else f'https://api.telegram.org/bot{TOKEN}/sendPhoto',
                          data={'chat_id': ADMIN, 'caption': cap, 'parse_mode': 'HTML'},
                          files={'document' if os.environ.get('AS_FILE') else 'photo': ('report.png', fh, 'image/png')}, timeout=60).json()
    print('telegram', r.get('ok'), r.get('description', ''))
    if not r.get('ok'): sys.exit(1)
