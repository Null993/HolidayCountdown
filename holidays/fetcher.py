"""Run network, calendar parsing and cache I/O outside the Qt event loop."""
from datetime import datetime
from time import sleep

import requests

from holidays.parser import parse_ics
from holidays.processor import merge_and_filter_holidays
from utils.storage import DEFAULTS, ROOT, write_atomic


def download(url):
    # The public feed works without a proxy. A stale Windows proxy can otherwise
    # block every refresh. Preserve the user's routing for custom endpoints.
    for attempt in range(2):
        try:
            with requests.Session() as session:
                session.trust_env = attempt > 0 or url != DEFAULTS["ics_url"]
                response = session.get(url, timeout=(6, 20))
                response.raise_for_status()
                return response.content.decode("utf-8-sig")
        except requests.RequestException as exc:
            if attempt or (exc.response is not None and exc.response.status_code < 500
                           and exc.response.status_code != 408):
                raise
            sleep(1)


def network_message(exc):
    if isinstance(exc, requests.exceptions.ProxyError):
        return "系统代理不可用"
    if isinstance(exc, requests.exceptions.SSLError):
        return "日历服务证书验证失败"
    if isinstance(exc, requests.Timeout):
        return "日历服务响应超时"
    if exc.response is not None:
        return f"日历服务返回 HTTP {exc.response.status_code}"
    return "日历服务连接失败"


def parse_calendar(text):
    if "BEGIN:VEVENT" not in text or "END:VCALENDAR" not in text:
        raise ValueError("日历内容不完整")
    return merge_and_filter_holidays(parse_ics(text))


def refresh(url, cache, results, initial):
    # Only exchange plain values with the GUI. Closing the window never waits for HTTP.
    if initial:
        for path in (cache, ROOT / "holiday_data.ics"):
            try:
                rows = parse_calendar(path.read_text(encoding="utf-8-sig"))
                if rows:
                    results.put((rows, "已加载本地日历，正在同步…", False))
                    break
            except Exception:
                continue
    try:
        text = download(url)
        rows = parse_calendar(text)
        if not rows:
            results.put((None, "数据源暂无后续假期，保留本地日历", True))
            return
    except requests.RequestException as exc:
        results.put((None, network_message(exc), True))
        return
    except Exception:
        results.put((None, "日历格式异常，未覆盖缓存", True))
        return
    try:
        write_atomic(cache, text)
        status = datetime.now().strftime("已同步  %H:%M")
    except OSError:
        status = "已更新，但无法写入缓存"
    results.put((rows, status, True))
