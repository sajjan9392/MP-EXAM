"""लीडरबोर्ड (Firestore lb) से: किस परीक्षा के कितने छात्र रोज़ का क्विज़ दे रहे हैं — सभी ऐप वर्ज़न।
बोर्ड: lb/D-<सोमवार>-<exam>/u/<uid> {n, dist, pts, d:{YYYY-MM-DD: अंक}}"""
import json, os, datetime, collections, requests
from google.oauth2 import service_account
from google.auth.transport.requests import Request
sa = json.loads(os.environ['SA']); P = sa['project_id']
c = service_account.Credentials.from_service_account_info(sa, scopes=['https://www.googleapis.com/auth/datastore']); c.refresh(Request())
H = {'Authorization': 'Bearer ' + c.token}
B = f'https://firestore.googleapis.com/v1/projects/{P}/databases/(default)/documents'
ist = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)
mon = lambda d: (d - datetime.timedelta(days=d.weekday())).strftime('%Y-%m-%d')
weeks = {mon(ist.date()), mon(ist.date() - datetime.timedelta(days=7))}
days = [(ist.date() - datetime.timedelta(days=i)).isoformat() for i in range(1, 8)]
boards, tok = [], None
while True:
    r = requests.get(f'{B}/lb', headers=H, params={'pageSize': 300, 'showMissing': 'true', 'mask.fieldPaths': 'x', **({'pageToken': tok} if tok else {})}).json()
    boards += [d['name'].split('/')[-1] for d in r.get('documents', [])]
    tok = r.get('nextPageToken')
    if not tok: break
per_day = collections.defaultdict(collections.Counter); week_users = collections.Counter(); dist = collections.Counter()
for b in boards:
    if not b.startswith('D-') or b[2:12] not in weeks: continue
    ex = b[13:]; tok = None
    while True:
        r = requests.get(f'{B}/lb/{b}/u', headers=H, params={'pageSize': 300, **({'pageToken': tok} if tok else {})}).json()
        for doc in r.get('documents', []):
            f = doc.get('fields', {}); dmap = f.get('d', {}).get('mapValue', {}).get('fields', {})
            if b[2:12] == mon(ist.date()): week_users[ex] += 1
            for k in dmap: per_day[k][ex] += 1
            if dmap and b[2:12] == mon(ist.date()): dist[f.get('dist', {}).get('stringValue', '?')] += 1
        tok = r.get('nextPageToken')
        if not tok: break
print('BOARDS', len(boards))
for d in days[:3]: print('DAY', d, dict(per_day[d].most_common()))
print('WEEK', dict(week_users.most_common()))
print('DIST', dict(dist.most_common(10)))
