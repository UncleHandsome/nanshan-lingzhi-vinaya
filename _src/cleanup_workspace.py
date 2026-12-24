# -*- coding: utf-8 -*-
"""工作區暫存檔清理（防呆白名單，預設 dry-run 只列不刪）。

用法：
  python -X utf8 _src/cleanup_workspace.py           # 只列出將刪的暫存檔
  python -X utf8 _src/cleanup_workspace.py --apply   # 實際刪除 AUTO 清單

安全設計：
- 只刪白名單模式；git 追蹤中檔案永不刪（自動排除）。
- 永不進入 .workbuddy-ai、.git；永不碰金鑰檔與底本六書。
- _備份_* 與審閱進行中資料只列「需人工確認」，不自動刪。
規則說明見 AGENTS.md 第 9 節。
"""
import fnmatch
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {'.git', '.workbuddy-ai'}
KEY_HINTS = ('.gh_token', '_key', '_key.bak')


def tracked_files():
    try:
        out = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True,
                             text=True, encoding='utf-8', errors='replace')
        return {ln.replace('/', os.sep) for ln in out.stdout.splitlines() if ln.strip()}
    except Exception:
        return set()


def is_auto(rel):
    name = os.path.basename(rel)
    parts = rel.split(os.sep)
    if '__pycache__' in parts:
        return True
    if name.endswith(('.pyc', '.pyo')):
        return True
    if name.startswith('~$'):  # Word 暫存鎖定檔
        return True
    if fnmatch.fnmatch(name, '*.tmp'):
        return True
    # _src 根目錄的執行產出（log／截圖／審閱中間檔）
    if len(parts) == 2 and parts[0] == '_src':
        if name.startswith(('_log_', '_shot_', '_REVIEW_')):
            return True
        if name in ('_val_btn.txt', '_download_online.html', '_p002_online.html'):
            return True
        if '_out' in name and name.endswith('.txt'):
            return True
    # 根目錄散落的暫存／備份設定檔
    if len(parts) == 1:
        if fnmatch.fnmatch(name, '*.log') or fnmatch.fnmatch(name, '_nav_before_*.json') or name == 'qwk.txt':
            return True
    # 定稿備份檔（套用工具每次寫回產生的 _舊_／_before_ 檔，git 歷史已取代）
    if parts and parts[0] == '定稿':
        if fnmatch.fnmatch(name, '_舊_*.jsonl') or fnmatch.fnmatch(name, '*_before_*.jsonl'):
            return True
        if '.bak' in name or name == 'run.log':
            return True
        if fnmatch.fnmatch(name, '*_before_*.json'):
            return True
    # docs 生成暫存
    if parts and parts[0] == 'docs' and name.endswith('.new'):
        return True
    # 套用工具的執行記錄（定稿備份另由工具寫在 定稿/_舊_*，不在此限）
    if parts and parts[0] == '_apply_log':
        return True
    # 注意：_退役頁面/ 不自動刪（內容可達數 GB 舊版成品，且本腳本為永久刪除），只列提醒
    return False


def is_report_only(rel):
    parts = rel.split(os.sep)
    name = parts[0]
    if name == '_退役頁面':
        return '重建退役區（舊版頁面／ZIP／PDF，體積大，只提醒不自動刪；確認後用回收站分批清）'
    if fnmatch.fnmatch(name, '_備份_*'):
        return '回滾備份目錄（確認不再需要回滾再人工刪）'
    if len(parts) >= 2 and parts[1].startswith('_備份_'):
        return '定稿／底本內的備份（同上）'
    if name == '各篇審閱稿6000_20261220':
        return '審閱稿（可能有進行中回覆，確認後可用 mk_gepian_txt.py 重產再刪）'
    if name == '待更新WORD':
        return '待更新 Word 收件夾（處理完畢後原件備份到專案外再清）'
    if len(parts) == 2 and parts[0] == 'TXT_句讀校定' and name.startswith('_備份_'):
        return '底本同步備份（非今日的可刪，今日的保留回滾）'
    return None


def main():
    apply = '--apply' in sys.argv[1:]
    tracked = tracked_files()
    auto = []
    report = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT)
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            rel = fn if rel_dir == '.' else os.path.join(rel_dir, fn)
            if rel in tracked:
                continue
            if any(h in fn for h in KEY_HINTS):
                continue
            if is_auto(rel):
                fp = os.path.join(dirpath, fn)
                try:
                    sz = os.path.getsize(fp)
                except OSError:
                    sz = 0
                auto.append((rel, sz))
            else:
                why = is_report_only(rel)
                if why:
                    report.setdefault(why, []).append(rel)
    total = sum(sz for _r, sz in auto)
    print(f'=== AUTO 可刪暫存（白名單）共 {len(auto)} 檔、{total / 1048576:.1f} MB ===')
    for rel, sz in auto:
        print(f'  {rel} ({sz / 1024:.0f} KB)')
    if report:
        print('\n=== 需人工確認（不會自動刪）===')
        for why, files in sorted(report.items()):
            print(f'  [{why}] {len(files)} 檔，例如：{files[0]}')
    if not apply:
        print('\n[dry-run] 未刪除任何東西。確認清單無誤後，加 --apply 執行：')
        print('  python -X utf8 _src/cleanup_workspace.py --apply')
        return 0
    deleted = 0
    for rel, _sz in auto:
        try:
            os.remove(os.path.join(ROOT, rel))
            deleted += 1
        except OSError as e:
            print(f'  [失敗] {rel}: {e}')
    # 順手移除清掉後變空的 __pycache__
    for dirpath, dirnames, _filenames in os.walk(ROOT):
        if '__pycache__' in dirnames:
            p = os.path.join(dirpath, '__pycache__')
            try:
                if not os.listdir(p):
                    os.rmdir(p)
            except OSError:
                pass
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
    print(f'已刪除 {deleted} 檔（需人工確認清單保持不動）。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
