#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
polite.py — 爬蟲共用的限速（不分線程，同一網站每 INTERVAL 秒最多送出一次請求）

用法：把 requests.get 換成 polite.get，或 requests.Session() 換成 polite.Session()。
收到 403／429 代表網站不希望再抓：立刻結束整支程式，不重試、不換方式繞過，
也不會走到寫檔那一步，所以舊的 raw 檔不會被不完整的資料蓋掉。

駅探用 tools/ekitan.py 自己的 INTERVAL（有接續進度的功能）。
"""
import os
import sys
import time
import threading
from urllib.parse import urlparse

import requests

INTERVAL = 1.0           # 秒；要更慢就調大，不要調小

_lock = threading.Lock()
_next = {}               # 網站 → 下一次可以送出的時間


def _wait(url):
    host = urlparse(url).netloc
    with _lock:
        now = time.monotonic()
        slot = max(now, _next.get(host, 0))
        _next[host] = slot + INTERVAL
    time.sleep(slot - now)


def _check(response):
    if response.status_code in (403, 429):
        print(f"\n⛔ {response.url} 回 {response.status_code}，停止爬取（沒有寫入任何檔案）。請隔天再試，不要連續重跑。",
              file=sys.stderr, flush=True)
        sys.stdout.flush()
        os._exit(1)      # sys.exit 在工作線程裡會被 except 吃掉
    return response


class Session(requests.Session):
    def request(self, method, url, **kwargs):
        _wait(url)
        return _check(super().request(method, url, **kwargs))


def get(url, **kwargs):
    _wait(url)
    return _check(requests.get(url, **kwargs))
