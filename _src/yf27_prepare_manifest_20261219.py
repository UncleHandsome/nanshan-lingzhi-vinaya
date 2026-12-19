# -*- coding: utf-8 -*-
"""yf27：上傳前先產生新 Release 的 download_manifest（網址可預測），並重建下載頁與離線版，
使離線包內的下載連結也指向新版。make_release.py 上傳後會以實際 release_url 覆寫同一份 manifest。"""
import glob, io, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_release as MR

commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=MR.B,
                        capture_output=True, text=True).stdout.strip()
tag = 'books-%s-%s' % (time.strftime('%Y%m%d'), commit)
owner, repo = MR.repo_slug()
base = 'https://github.com/%s/%s/releases/download/%s/' % (owner, repo, tag)
files = []
for d, kind, layout in MR.DIRS:
    for p in sorted(glob.glob(os.path.join(MR.B, d, '*'))):
        if os.path.isfile(p):
            fn = os.path.basename(p)
            files.append((p, fn, MR.ascii_name(fn), kind, layout))
for p in sorted(glob.glob(os.path.join(MR.BUNDLE_DIR, '*.zip'))):
    fn = os.path.basename(p)
    key = fn.replace('白話對照本_', '').replace('.zip', '')
    files.append((p, fn, MR.BUNDLE_ASCII.get(key, 'bundle') + '.zip', 'zip', ''))
p = os.path.join(MR.BUNDLE_DIR, '南山律典網站離線版.html')
if os.path.exists(p):
    files.append((p, os.path.basename(p), 'offline-site.html', 'offline', ''))
man = {
    'tag': tag, 'commit': commit, 'generated': time.strftime('%Y-%m-%d %H:%M'),
    'release_url': 'https://github.com/%s/%s/releases/tag/%s' % (owner, repo, tag),
    'files': [{'name': fn, 'asset': an, 'kind': kind, 'layout': layout,
               'size': os.path.getsize(p), 'url': base + MR.urllib.parse.quote(an)}
              for p, fn, an, kind, layout in files],
}
io.open(MR.MANIFEST, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(man, ensure_ascii=False, indent=1) + '\n')
print('manifest prepared:', tag, len(files), flush=True)
