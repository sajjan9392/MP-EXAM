"""सभी परीक्षाओं का लीडरबोर्ड (इस सप्ताह + पिछला सप्ताह) — base64 JSON लॉग में"""
import json, os, base64, datetime, requests
from google.oauth2 import service_account
from google.auth.transport.requests import Request
sa = json.loads(os.environ['SA']); c = service_account.Credentials.from_service_account_info(sa, scopes=['https://www.googleapis.com/auth/datastore']); c.refresh(Request())
H = {'Authorization': 'Bearer ' + c.token}; B = f"https://firestore.googleapis.com/v1/projects/{sa['project_id']}/databases/(default)/documents"
ist = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).date()
mon = ist - datetime.timedelta(days=ist.weekday()); weeks = [mon.isoformat(), (mon - datetime.timedelta(days=7)).isoformat()]
def docs(path, p):
    tok = None
    while True:
        r = requests.get(f'{B}/{path}', headers=H, params={**p, **({'pageToken': tok} if tok else {})}).json()
        yield from r.get('documents', []); tok = r.get('nextPageToken')
        if not tok: break
val = lambda f: f.get('stringValue', f.get('integerValue', f.get('doubleValue')))
out = {}
for d in docs('lb', {'pageSize': 300, 'showMissing': 'true', 'mask.fieldPaths': 'x'}):
    b = d['name'].split('/')[-1]
    if not b.startswith('D-') or b[2:12] not in weeks: continue
    rows = []
    for u in docs(f'lb/{b}/u', {'pageSize': 300}):
        f = u.get('fields', {})
        rows.append({'n': val(f.get('n', {})), 'dist': val(f.get('dist', {})), 'pts': float(val(f.get('pts', {})) or 0), 'days': len(f.get('d', {}).get('mapValue', {}).get('fields', {}))})
    out.setdefault(b[2:12], {})[b[13:]] = sorted(rows, key=lambda r: -r['pts'])
print('BOARD', base64.b64encode(json.dumps(out, ensure_ascii=False).encode()).decode())
