"""언론사 RSS에서 제목을 모아 news.json으로 저장합니다. (추가 설치 불필요)"""
import html, json, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

# 분야별 뉴스 주소. 줄을 지우거나 추가해서 바꿀 수 있습니다.
FEEDS = {
    "종합": [("연합뉴스", "https://www.yna.co.kr/rss/news.xml"),
             ("세계일보", "https://www.segye.com/Articles/RSSList/segye_recent.xml")],
    "경제": [("한국경제", "https://www.hankyung.com/feed/economy"),
             ("세계일보", "https://www.segye.com/Articles/RSSList/segye_economy.xml")],
    "주식": [("한국경제", "https://www.hankyung.com/feed/finance"),
             ("매일경제", "https://www.mk.co.kr/rss/50200011/")],
}
PER_SECTION = 12
MAX_AGE = timedelta(hours=24)
KST = timezone(timedelta(hours=9))


def parse_date(text):
    try:
        d = parsedate_to_datetime(re.sub(r",\s*", ", ", (text or "").strip()))
        return d if d.tzinfo else d.replace(tzinfo=KST)
    except Exception:
        return None


def read_feed(source, url, now):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; personal-dashboard)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read().strip())
    items = []
    for it in root.iter("item"):
        title = " ".join(html.unescape(it.findtext("title") or "").split())
        date = parse_date(it.findtext("pubDate"))
        if title and (date is None or now - date <= MAX_AGE):
            items.append({"title": title, "source": source})
    return items


def main(path="news.json"):
    now = datetime.now(KST)
    try:
        with open(path, encoding="utf-8") as f:
            old = {s["name"]: s["items"] for s in json.load(f)["sections"]}
    except (OSError, ValueError, KeyError):
        old = {}
    seen, sections, fresh = set(), [], False
    # 겹치는 기사는 분야별 칸에 우선 배정하고 종합에서는 뺍니다.
    for name in reversed(list(FEEDS)):
        pools = []
        for source, url in FEEDS[name]:
            try:
                pools.append(read_feed(source, url, now))
                print(f"[성공] {name} {source}: {len(pools[-1])}건")
            except Exception as e:
                print(f"[실패] {name} {source}: {e}")
        picked = []
        for i in range(max(map(len, pools), default=0)):  # 언론사를 번갈아 배치
            for pool in pools:
                if i < len(pool) and pool[i]["title"] not in seen and len(picked) < PER_SECTION:
                    seen.add(pool[i]["title"])
                    picked.append(pool[i])
        fresh = fresh or bool(picked)
        sections.insert(0, {"name": name, "items": picked or old.get(name, [])})
    if not fresh:
        sys.exit("모든 뉴스 주소에서 가져오지 못해 기존 뉴스를 유지합니다.")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"updated": now.isoformat(timespec="seconds"), "sections": sections}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
