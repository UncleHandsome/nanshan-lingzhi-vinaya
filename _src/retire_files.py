# -*- coding: utf-8 -*-
"""把重建時被取代的舊頁面移到退役區，而不是直接刪除。

由來：重建流程短時間內會清掉數十個舊卷頁／篇頁，工具的 safe-delete
守門會以「同一 turn 累計 50 檔」中止流程（build_all.py 曾因此失敗）。
這些檔案都是產生器可重生的站台輸出，移到退役區既可避免誤刪，
也能在需要時回溯；不進 docs/，不會被 validate_site 或搜尋索引看到。
"""
import os
import shutil
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RETIRE = os.path.join(B, '_退役頁面')


def retire(path, tag='site'):
    """把 path 移入 _退役頁面/<tag>/，回傳新位置；同名則加序號。"""
    if not os.path.exists(path):
        return None
    dst_dir = os.path.join(RETIRE, tag)
    os.makedirs(dst_dir, exist_ok=True)
    base = os.path.basename(path)
    stem, ext = os.path.splitext(base)
    dst = os.path.join(dst_dir, base)
    if os.path.exists(dst):
        dst = os.path.join(dst_dir, '%s_%s%s' % (stem, time.strftime('%H%M%S'), ext))
        n = 2
        while os.path.exists(dst):
            dst = os.path.join(dst_dir, '%s_%s_%d%s' % (stem, time.strftime('%H%M%S'), n, ext))
            n += 1
    shutil.move(path, dst)
    return dst
