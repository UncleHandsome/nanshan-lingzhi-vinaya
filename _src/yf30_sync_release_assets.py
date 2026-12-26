# -*- coding: utf-8 -*-
"""yf30：同步本機交付物與 GitHub Release 資產。

用法：
  python -X utf8 _src/yf30_sync_release_assets.py --local-only   # 只更新 manifest 大小
  GH_TOKEN=... python -X utf8 _src/yf30_sync_release_assets.py   # 上傳所有大小不同的資產並更新 manifest

比對依據為 manifest 的 asset 名稱與遠端 Release 同名資產的 size；
大小不同才刪除重傳，其餘資產（例如未改動的 104 份 Word/PDF）原樣保留。
"""
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request

from build_download_page import filekey

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(B, 'docs', 'download_manifest.json')
API = 'https://api.github.com'
REPO = 'UncleHandsome/nanshan-lingzhi-vinaya'
TOKEN = os.environ.get('GH_TOKEN', '')


def local_path(f):
    kind = f['kind']
    if kind in ('docx', 'pdf'):
        layout = f.get('layout') or ('雙欄' if 'double' in f.get('asset', '') else '單欄')
        return os.path.join(B, '白話對照本', '標楷_%s_%s' % (layout, kind.upper()), f['name'])
    return os.path.join(B, '打包下載_ZIP', f['name'])


def req(method, url, data=None, ctype='application/json', retries=6):
    """GitHub API 請求；對暫時性網路中斷（連線重置／逾時／5xx）作指數退避重試。"""
    body = None if data is None else (data if isinstance(data, bytes) else json.dumps(data).encode())
    r = urllib.request.Request(url, data=body, method=method, headers={
        'Authorization': 'token ' + TOKEN,
        'Accept': 'application/vnd.github+json',
        'Content-Type': ctype,
        'User-Agent': 'nanshan-asset-sync'})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(r, timeout=600) as resp:
                raw = resp.read().decode('utf-8') or '{}'
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == retries - 1:
                raise
            print('HTTP %s，重試 %d/%d：%s' % (e.code, attempt + 1, retries, url.split('/')[-1]), flush=True)
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
            if attempt == retries - 1:
                raise
            print('連線中斷（%s），重試 %d/%d：%s' % (e, attempt + 1, retries, url.split('/')[-1]), flush=True)
        time.sleep(min(2 ** attempt, 20))


def main():
    local_only = '--local-only' in sys.argv
    # 大小相同但內容變了（例如只調換順序）時，可用 --force-asset <資產名> 強制重傳
    force = {sys.argv[i + 1] for i, a in enumerate(sys.argv)
             if a == '--force-asset' and i + 1 < len(sys.argv)}
    man = json.load(io.open(MANIFEST, encoding='utf-8'))
    # 依法排序：卷上→卷中→卷下、卷一→卷二→卷三（字串排序會讓「下」跑到「中」前）
    man['files'].sort(key=lambda f: filekey(f['name']))
    tag = man['tag']
    changed = []
    for f in man['files']:
        p = local_path(f)
        if not os.path.exists(p):
            if local_only:
                # 乾淨狀態第一輪同步時離線包尚未產生：保留 manifest 原大小，警告後繼續，
                # 第二輪同步（離線包產生後）會補上正確大小。
                print('警告（local-only）：缺檔，保留 manifest 原大小：%s' % p)
                changed.append(f)
                continue
            raise SystemExit('缺檔：%s' % p)
        f['size'] = os.path.getsize(p)
        changed.append(f)

    if local_only:
        io.open(MANIFEST, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(man, ensure_ascii=False, indent=1) + '\n')
        print('manifest 大小已更新（%d 檔），未上傳' % len(changed))
        return

    if not TOKEN:
        raise SystemExit('需要 GH_TOKEN')
    rel = req('GET', '%s/repos/%s/releases/tags/%s' % (API, REPO, tag))
    remote = {a['name']: a for a in rel['assets']}
    todo = []
    for f in changed:
        a = remote.get(f['asset'])
        if a is None or a['size'] != f['size'] or f['asset'] in force:
            todo.append((f, a))
    print('release', tag, '需更新 %d / %d 檔' % (len(todo), len(changed)), flush=True)
    for i, (f, a) in enumerate(todo, 1):
        if a:
            req('DELETE', a['url'])
        data = io.open(local_path(f), 'rb').read()
        new = req('POST',
                  'https://uploads.github.com/repos/%s/releases/%s/assets?name=%s'
                  % (REPO, rel['id'], f['asset']), data, 'application/octet-stream')
        print('%3d %-28s %10d -> %10d' % (i, f['asset'], a['size'] if a else 0, new['size']), flush=True)

    io.open(MANIFEST, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(man, ensure_ascii=False, indent=1) + '\n')
    print('manifest 已寫入')


if __name__ == '__main__':
    main()
