（三）JSONL 結構化結果：在文末輸出以下固定錨點區塊，每個輸入條目（以 ## 區隔；未附時整篇為一筆）對應一行 JSONL（勿加 code fence）。status 判定規則：全段皆有確切依據可譯填 "ok"；只要含有任何「存疑待查」處（含僅局部存疑之混合段），為避免未經確認的譯文自動發布，整體一律填 "uncertain"：

<<<JSONL_START>>>
{"key":"僅填##後的純代號（若含「書名/」則去除書名與斜線；未附##時留空）","status":"ok|uncertain","note":"ok留空；uncertain時簡述存疑之處","translation":"status為ok時填完整白話譯文；uncertain時留空"}
<<<JSONL_END>>>
