# -*- coding: utf-8 -*-
"""yf29：以最新離線版資產替換既有 Release 的 offline-site.html 與 offline-site.zip，
並同步 download_manifest.json 中的檔案大小。定稿更新後只要重跑離線版產生器＋本腳本即可，
不需重新上傳 128 份 Word/PDF。"""
import io
import json
import os
import urllib.request

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ['GH_TOKEN']
API = 'https://api.github.com'
REPO = 'UncleHandsome/nanshan-lingzhi-vinaya'
TAG = 'books-20261220-67cda1b'
MANIFEST = os.path.join(B, 'docs', 'download_manifest.json')
ASSETS = [
    ('offline-site.html', os.path.join(B, '打包下載_ZIP', '南山律典網站離線版.html')),
    ('offline-site.zip', os.path.join(B, '打包下載_ZIP', '南山律典網站離線版.zip')),
]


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
print('release', rel['tag_name'], rel['id'])
man = json.load(io.open(MANIFEST, encoding='utf-8'))
for asset_name, local in ASSETS:
    old = [a for a in rel['assets'] if a['name'] == asset_name]
    assert len(old) == 1, (asset_name, old)
    print('old', asset_name, old[0]['id'], old[0]['size'])
    req('DELETE', old[0]['url'])
    data = io.open(local, 'rb').read()
    new = req('POST',
              'https://uploads.github.com/repos/%s/releases/%s/assets?name=%s'
              % (REPO, rel['id'], asset_name), data, 'application/octet-stream')
    print('new', asset_name, new['id'], new['size'])
    for f in man['files']:
        if f['asset'] == asset_name:
            f['size'] = len(data)

io.open(MANIFEST, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(man, ensure_ascii=False, indent=1) + '\n')
print('manifest updated')
