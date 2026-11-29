# -*- coding: utf-8 -*-
"""GitHub Releases 工具：列出 releases／替換資產檔（token 由 .gh_token 讀取，不輸出）。"""
import argparse
import io
import json
import os
import urllib.parse
import urllib.request

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = io.open(os.path.join(B, '.gh_token'), encoding='utf-8').read().strip()
OWNER, REPO = 'UncleHandsome', 'nanshan-lingzhi-vinaya'
API = 'https://api.github.com'


def req(url, method='GET', data=None, headers=None):
    h = {'Authorization': 'token ' + TOKEN,
         'Accept': 'application/vnd.github+json',
         'User-Agent': 'dsh-agent'}
    if headers:
        h.update(headers)
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(r) as resp:
        body = resp.read()
        return resp.status, (json.loads(body) if body else None)


def releases():
    out, page = [], 1
    while True:
        st, data = req('%s/repos/%s/%s/releases?per_page=100&page=%d' % (API, OWNER, REPO, page))
        if not data:
            break
        out += data
        if len(data) < 100:
            break
        page += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--match', default='', help='列出含此字樣的資產')
    ap.add_argument('--upload-release', default='', help='release tag（或 latest）')
    ap.add_argument('--file', action='append', default=[], help='本機檔案路徑')
    a = ap.parse_args()

    if a.list or not a.upload_release:
        rs = releases()
        print('releases', len(rs))
        for r in rs[:5]:
            print(r['tag_name'], r.get('name'), r['created_at'],
                  'assets', len(r.get('assets', [])))
        if a.match:
            for r in rs:
                for aset in r.get('assets', []):
                    if a.match in aset['name']:
                        print(r['tag_name'], aset['id'], aset['name'], aset['size'])
        return

    rs = releases()
    rel = rs[0] if a.upload_release == 'latest' else next(
        (r for r in rs if r['tag_name'] == a.upload_release), None)
    if not rel:
        raise SystemExit('release 不存在: ' + a.upload_release)
    print('release', rel['tag_name'], 'id', rel['id'])
    have = {x['name']: x for x in rel.get('assets', [])}
    for path in a.file:
        name = os.path.basename(path)
        if name in have:
            st, _ = req('%s/repos/%s/%s/releases/assets/%d'
                        % (API, OWNER, REPO, have[name]['id']), method='DELETE')
            print('del old', name, st)
        data = io.open(path, 'rb').read()
        url = ('https://uploads.github.com/repos/%s/%s/releases/%d/assets?name=%s'
               % (OWNER, REPO, rel['id'], urllib.parse.quote(name)))
        st, res = req(url, method='POST', data=data,
                      headers={'Content-Type': 'application/octet-stream'})
        print('upload', name, st, (res or {}).get('browser_download_url'))


if __name__ == '__main__':
    main()
