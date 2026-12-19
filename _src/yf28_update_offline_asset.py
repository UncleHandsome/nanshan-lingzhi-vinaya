# -*- coding: utf-8 -*-
"""yf28：以新版單一 HTML 替換既有 Release 的 offline-site.html，並更新 manifest 的size。"""
import io, json, os, urllib.request, urllib.error

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ['GH_TOKEN']
API = 'https://api.github.com'
REPO = 'UncleHandsome/nanshan-lingzhi-vinaya'
TAG = 'books-20261220-67cda1b'
LOCAL = os.path.join(B, '打包下載_ZIP', '南山律典網站離線版.html')
MANIFEST = os.path.join(B, 'docs', 'download_manifest.json')


def req(method, url, data=None, ctype='application/json'):
    body = None if data is None else (data if isinstance(data, bytes) else json.dumps(data).encode())
    r = urllib.request.Request(url, data=body, method=method, headers={
        'Authorization': 'token ' + TOKEN,
        'Accept': 'application/vnd.github+json',
        'Content-Type': ctype,
        'User-Agent': 'nanshan-offline-update'})
    with urllib.request.urlopen(r, timeout=600) as resp:
        raw = resp.read().decode('utf-8') or '{}'
    return json.loads(raw)


rel = req('GET', '%s/repos/%s/releases/tags/%s' % (API, REPO, TAG))
old = [a for a in rel['assets'] if a['name'] == 'offline-site.html']
assert len(old) == 1, old
print('old asset', old[0]['id'], old[0]['size'])
req('DELETE', old[0]['url'])
with io.open(LOCAL, 'rb') as f:
    data = f.read()
new = req('POST', 'https://uploads.github.com/repos/%s/releases/%s/assets?name=offline-site.html'
          % (REPO, rel['id']), data, 'application/octet-stream')
print('new asset', new['id'], new['size'])
man = json.load(io.open(MANIFEST, encoding='utf-8'))
for f in man['files']:
    if f['kind'] == 'offline':
        f['size'] = len(data)
io.open(MANIFEST, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(man, ensure_ascii=False, indent=1) + '\n')
print('manifest updated', len(data))
