# -*- coding: utf-8 -*-
"""用 xz04 的譯文重出第02、03篇 Word（沿用 mk_pian23_docx 的版面）。"""
import importlib.util
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('docx23', os.path.join(B, '_src', 'mk_pian23_docx.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

m.TRD = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129', '_docx_src')
m.OUT = os.path.join(B, '合編本_第2第3篇_重出_20261129')
m.main()
