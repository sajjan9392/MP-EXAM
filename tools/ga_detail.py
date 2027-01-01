"""विस्तृत उपयोग रिपोर्ट के लिए कच्चा डेटा (JSON) — GA4 + लीडरबोर्ड। START..END (डिफ़ॉल्ट 2026-12-14..yesterday)"""
import json, os, sys, collections, datetime, requests
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DAY', 'yesterday')
import ga_report as G
run = G.ga_client()
S, E = os.environ.get('START', '2026-12-14'), os.environ.get('END', 'yesterday')
R = [{'startDate': S, 'endDate': E}]
def q(dims, mets, flt=None, order=None, limit=50):
    b = {'dateRanges': R, 'dimensions': [{'name': d} for d in dims], 'metrics': [{'name': m} for m in mets], 'limit': limit}
    if flt: b['dimensionFilter'] = flt
    if order: b['orderBys'] = [{'metric': {'metricName': order}, 'desc': True}]
    res = run(b)
    return [[x.get('value') for x in r.get('dimensionValues', [])] + [float(x.get('value') or 0) for x in r.get('metricValues', [])] for r in (res or {}).get('rows', [])]
ev = lambda n: {'filter': {'fieldName': 'eventName', 'stringFilter': {'value': n}}}
EVS = ['quiz_start', 'quiz_finish', 'quiz_quit', 'group_create', 'group_join', 'group_test_add', 'select_exam', 'join_click', 'update_shown', 'update_click', 'rate_prompt']
O = {}
md = run.meta(); O['custom'] = [x['apiName'] for x in md.get('dimensions', []) if x['apiName'].startswith('custom')]
O['total'] = q([], ['totalUsers', 'newUsers', 'activeUsers', 'sessions', 'userEngagementDuration', 'screenPageViews', 'eventCount'])
O['daily'] = sorted(q(['date'], ['activeUsers', 'newUsers', 'sessions', 'userEngagementDuration'], limit=100))
O['daily_ev'] = sorted(q(['date', 'eventName'], ['eventCount'], {'filter': {'fieldName': 'eventName', 'inListFilter': {'values': EVS}}}, limit=1000))
O['events'] = q(['eventName'], ['eventCount', 'totalUsers'], order='eventCount', limit=60)
O['screens'] = q(['unifiedScreenName'], ['screenPageViews', 'userEngagementDuration', 'totalUsers'], order='screenPageViews', limit=40)
O['city'] = q(['city', 'region'], ['totalUsers', 'sessions'], order='totalUsers', limit=30)
O['region'] = q(['region'], ['totalUsers'], order='totalUsers', limit=15)
O['ver'] = q(['appVersion'], ['totalUsers'], order='totalUsers')
O['device'] = q(['mobileBrandName'], ['totalUsers'], order='totalUsers', limit=12)
O['osver'] = q(['operatingSystemVersion'], ['totalUsers'], order='totalUsers', limit=10)
O['hour'] = sorted(q(['hour'], ['activeUsers', 'eventCount'], limit=30))
O['dow'] = sorted(q(['dayOfWeek'], ['activeUsers', 'sessions'], limit=10))
O['nvr'] = q(['newVsReturning'], ['activeUsers', 'sessions', 'userEngagementDuration'])
O['source'] = q(['firstUserSource', 'firstUserMedium'], ['totalUsers'], order='totalUsers', limit=15)
O['lang'] = q(['language'], ['totalUsers'], order='totalUsers', limit=8)
O['userprops'] = {}
for k in ('mode', 'exam'):
    if 'customEvent:' + k in O['custom']:
        O[k + '_start'] = q(['customEvent:' + k], ['eventCount', 'totalUsers'], ev('quiz_start'), 'eventCount')
        O[k + '_finish'] = q(['customEvent:' + k], ['eventCount'], ev('quiz_finish'), 'eventCount')
for k in ('exam', 'district', 'ui_lang'):
    if 'customUser:' + k in O['custom']:
        O['userprops'][k] = q(['customUser:' + k], ['totalUsers'], order='totalUsers', limit=20)
if 'customEvent:pct' in [x['apiName'] for x in md.get('metrics', [])]:
    O['pct'] = q([], ['customEvent:pct'], ev('quiz_finish'))
# लीडरबोर्ड — सभी सप्ताह, परीक्षा-वार छात्र
from google.oauth2 import service_account
from google.auth.transport.requests import Request
sa = json.loads(os.environ['SA']); c = service_account.Credentials.from_service_account_info(sa, scopes=['https://www.googleapis.com/auth/datastore']); c.refresh(Request())
H = {'Authorization': 'Bearer ' + c.token}; B = f"https://firestore.googleapis.com/v1/projects/{sa['project_id']}/databases/(default)/documents"
def docs(path, mask=None):
    tok = None
    while True:
        p = {'pageSize': 300, 'showMissing': 'true'} if path == 'lb' else {'pageSize': 300}
        if mask: p['mask.fieldPaths'] = mask
        if tok: p['pageToken'] = tok
        r = requests.get(f'{B}/{path}', headers=H, params=p).json()
        yield from r.get('documents', []); tok = r.get('nextPageToken')
        if not tok: break
wk = collections.defaultdict(collections.Counter); days = collections.Counter(); dist = collections.Counter(); uids = set()
for d in docs('lb', 'x'):
    b = d['name'].split('/')[-1]
    if not b.startswith('D-'): continue
    w, ex = b[2:12], b[13:]
    for u in docs(f'lb/{b}/u'):
        f = u.get('fields', {}); wk[w][ex] += 1; uids.add(u['name'].split('/')[-1])
        dist[f.get('dist', {}).get('stringValue', '?')] += 1
        for k in f.get('d', {}).get('mapValue', {}).get('fields', {}): days[k] += 1
O['lb_weeks'] = {w: dict(v) for w, v in sorted(wk.items())}
O['lb_days'] = dict(sorted(days.items())); O['lb_dist'] = dict(dist.most_common(25)); O['lb_unique'] = len(uids)
gr = 0; gm = 0
for g in docs('groups', 'name'):
    gr += 1
    gm += sum(1 for _ in docs(g['name'].split('/documents/')[1] + '/m', 'x'))
O['groups'] = {'groups': gr, 'members': gm}
rp = 0
for _ in docs('reports', 'x'): rp += 1
O['reports'] = rp
import base64; print('DETAIL', base64.b64encode(json.dumps(O, ensure_ascii=False).encode()).decode())
