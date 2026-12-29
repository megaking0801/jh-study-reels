"""把 data.json 塞進 index.html，變成一個可以單獨打開的預覽檔。用法：python3 admin/preview.py data.json 輸出.html"""
import os, sys
h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"), encoding="utf-8").read()
d = open(sys.argv[1], encoding="utf-8").read().replace("<", "\\u003c")
open(sys.argv[2], "w", encoding="utf-8").write(h.replace("<script>{", f'<script type="application/json" id="data">{d}</script>\n<script>{{', 1))
