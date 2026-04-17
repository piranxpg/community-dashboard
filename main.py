import os
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.stdout.reconfigure(line_buffering=True)

KST = timezone(timedelta(hours=9))
BASE_URL = "https://bbs.ruliweb.com"

# Cloudflare 설정
CF_API_TOKEN = os.getenv("CF_API_TOKEN", "").strip()
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"
CF_KV_KEY = "latest.json"

# 크롤링 설정
RULIWEB_BOARD_ID = os.getenv("RULIWEB_BOARD_ID", "300143").strip()
MAX_PAGES = int(os.getenv("MAX_PAGES", "50"))
LOOKBACK_HOURS = int(os.getenv("LOOKBACK_HOURS", "720"))   # 기본 30일
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "15"))
DETAIL_FETCH_DELAY = float(os.getenv("DETAIL_FETCH_DELAY", "0.15"))
ALLOW_EMPTY_UPLOAD = os.getenv("ALLOW_EMPTY_UPLOAD", "false").lower() == "true"
MAX_STORED_ITEMS = int(os.getenv("MAX_STORED_ITEMS", "2000"))

KEYWORDS = [
    "ㅇㅎ", "ㅎㅂ", "후방", "약후", "nsfw", "수위", "🔞",
    "피지컬", "몸매", "골반", "뒤태", "수영복", "비키니", "레깅스", "스타킹",
    "모델", "화보", "처자", "아이돌", "치어리더", "그라비아", "직캠", "bj",
    "ㅗㅜㅑ", "눈정화", "눈호강", "움짤",
]

NORMALIZED_KEYWORDS = [re.sub(r"\s+", "", k).lower() for k in KEYWORDS]


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def build_session() -> requests.Session:
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=1.0,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=frozenset(["GET", "HEAD"]),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)

    session = requests.Session()
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }
    )
    return session


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    absolute = urljoin(BASE_URL, url)
    parts = urlsplit(absolute)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", "", text or "").lower()


def title_matches(title: str) -> bool:
    clean = normalize_text(title)
    return any(keyword in clean for keyword in NORMALIZED_KEYWORDS)


def pick_attr(tag, *attrs: str) -> str:
    if not tag:
        return ""
    for attr in attrs:
        value = (tag.get(attr) or "").strip()
        if value:
            if value.startswith("//"):
                return "https:" + value
            return urljoin(BASE_URL, value)
    return ""


def looks_like_datetime(text: str) -> bool:
    text = (text or "").strip()
    patterns = [
        r"^\d{2}:\d{2}$",
        r"^\d{4}[.\-/]\d{2}[.\-/]\d{2}$",
        r"^\d{4}[.\-/]\d{2}[.\-/]\d{2}\s+\d{2}:\d{2}(:\d{2})?$",
        r"^\d{2}[.\-/]\d{2}\s+\d{2}:\d{2}$",
    ]
    return any(re.fullmatch(pattern, text) for pattern in patterns)


def parse_datetime_text(text: str, now: datetime):
    if not text:
        return None

    value = text.strip()
    formats = [
        "%H:%M",
        "%Y.%m.%d",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y.%m.%d %H:%M",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M",
        "%Y.%m.%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%m/%d %H:%M",
        "%m-%d %H:%M",
    ]

    for fmt in formats:
        try:
            parsed = datetime.strptime(value, fmt)
            if fmt == "%H:%M":
                return now.replace(hour=parsed.hour, minute=parsed.minute, second=0, microsecond=0)
            if fmt in ("%m/%d %H:%M", "%m-%d %H:%M"):
                return parsed.replace(year=now.year, tzinfo=KST)
            return parsed.replace(tzinfo=KST)
        except ValueError:
            continue

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", value):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(KST)
        except ValueError:
            return None

    try:
        return datetime.fromisoformat(value).astimezone(KST)
    except ValueError:
        return None


def extract_row_datetime_text(row) -> str:
    selectors = [
        "td.time",
        "td.date",
        "span.time",
        "span.date",
        ".time",
        ".date",
    ]
    for selector in selectors:
        node = row.select_one(selector)
        if node:
            text = node.get_text(" ", strip=True)
            if looks_like_datetime(text):
                return text

    for text in row.stripped_strings:
        if looks_like_datetime(text):
            return text

    return ""


def extract_title_anchor(row):
    anchors = []
    for a in row.select('a[href*="/read/"]'):
        href = a.get("href", "")
        if "comment" in href:
            continue
        title = a.get_text(" ", strip=True)
        if not title:
            continue
        anchors.append((len(title), a, title))

    if not anchors:
        return None, "", ""

    anchors.sort(key=lambda item: item[0], reverse=True)
    _, a, title = anchors[0]
    return a, canonicalize_url(a.get("href", "")), title


def extract_thumb_from_row(row) -> str:
    for img in row.select("img"):
        thumb = pick_attr(img, "data-src", "src", "data-original", "data-lazy-src")
        if thumb:
            return thumb
    return ""


def fetch_detail_meta(session: requests.Session, url: str, now: datetime) -> dict:
    meta = {"thumb": "", "date_dt": None}

    try:
        res = session.get(url, timeout=REQUEST_TIMEOUT)
        if res.status_code != 200:
            log(f"⚠️ 상세 페이지 응답 이상 {res.status_code}: {url}")
            return meta

        soup = BeautifulSoup(res.text, "html.parser")

        og_image = soup.select_one('meta[property="og:image"], meta[name="og:image"]')
        if og_image:
            meta["thumb"] = pick_attr(og_image, "content")

        date_candidates = []
        for selector, attr in [
            ('meta[property="article:published_time"]', "content"),
            ('meta[property="og:pubdate"]', "content"),
            ('meta[name="pubdate"]', "content"),
            ('time[datetime]', "datetime"),
            ('meta[itemprop="datePublished"]', "content"),
        ]:
            node = soup.select_one(selector)
            if node:
                value = (node.get(attr) or "").strip()
                if value:
                    date_candidates.append(value)

        for candidate in date_candidates:
            parsed = parse_datetime_text(candidate, now)
            if parsed:
                meta["date_dt"] = parsed
                break

        return meta

    except Exception as exc:
        log(f"⚠️ 상세 페이지 파싱 실패: {url} / {exc}")
        return meta


def crawl_ruliweb() -> list[dict]:
    board_base = f"{BASE_URL}/community/board/{RULIWEB_BOARD_ID}"
    now = datetime.now(KST)
    limit_time = now - timedelta(hours=LOOKBACK_HOURS)

    session = build_session()
    target_urls = [f"{board_base}/list?view=best"] + [
        f"{board_base}/list?page={page}" for page in range(1, MAX_PAGES + 1)
    ]

    seen = set()
    items = []

    log(f"⏰ 루리웹 수집 시작 / board={RULIWEB_BOARD_ID} / pages={MAX_PAGES} / lookback={LOOKBACK_HOURS}h")

    for list_url in target_urls:
        try:
            res = session.get(list_url, timeout=REQUEST_TIMEOUT)
            if res.status_code != 200:
                log(f"⚠️ 목록 페이지 응답 이상 {res.status_code}: {list_url}")
                continue

            soup = BeautifulSoup(res.text, "html.parser")
            rows = soup.select("tr")
            page_count = 0

            for row in rows:
                anchor, full_url, title = extract_title_anchor(row)
                if not anchor or not full_url or not title:
                    continue

                if full_url in seen:
                    continue

                if not title_matches(title):
                    continue

                thumb = extract_thumb_from_row(row)

                row_date_text = extract_row_datetime_text(row)
                date_dt = parse_datetime_text(row_date_text, now)

                detail_meta = fetch_detail_meta(session, full_url, now)
                if detail_meta["thumb"] and not thumb:
                    thumb = detail_meta["thumb"]
                if detail_meta["date_dt"]:
                    date_dt = detail_meta["date_dt"]

                if date_dt and date_dt < limit_time:
                    continue

                seen.add(full_url)
                items.append(
                    {
                        "site": "루리웹",
                        "title": title,
                        "url": full_url,
                        "thumb": thumb,
                        "date": (date_dt or now).strftime("%Y-%m-%d %H:%M:%S"),
                        "epoch": int((date_dt or now).timestamp()),
                    }
                )
                page_count += 1

                if DETAIL_FETCH_DELAY > 0:
                    time.sleep(DETAIL_FETCH_DELAY)

            log(f"🔎 {list_url} -> {page_count}건 발견")

        except Exception as exc:
            log(f"❌ 목록 페이지 처리 실패: {list_url} / {exc}")

    items.sort(key=lambda item: item["epoch"], reverse=True)
    log(f"✅ 신규 수집 {len(items)}건 확보")
    return items


def fetch_existing_from_kv() -> list[dict]:
    if not CF_API_TOKEN or not CF_ACCOUNT_ID or not CF_KV_ID:
        log("🚨 Cloudflare 환경변수(CF_API_TOKEN / CF_ACCOUNT_ID / CF_KV_ID)가 비어 있습니다.")
        return []

    key = quote(CF_KV_KEY, safe="")
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/{key}"
    headers = {
        "Authorization": f"Bearer {CF_API_TOKEN}",
    }

    try:
        res = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if res.status_code == 404:
            log("ℹ️ 기존 KV 데이터가 없습니다. 새로 시작합니다.")
            return []

        if res.status_code != 200:
            log(f"⚠️ 기존 KV 조회 실패 {res.status_code}: {res.text}")
            return []

        data = res.json()
        if isinstance(data, list):
            log(f"📥 기존 KV {len(data)}건 불러옴")
            return data

        log("⚠️ 기존 KV 데이터 형식이 리스트가 아닙니다. 무시합니다.")
        return []

    except Exception as exc:
        log(f"❌ 기존 KV 조회 예외: {exc}")
        return []


def merge_items(old_items: list[dict], new_items: list[dict]) -> list[dict]:
    merged = {}

    def safe_epoch(item: dict) -> int:
        if "epoch" in item:
            try:
                return int(item["epoch"])
            except Exception:
                pass

        date_str = item.get("date", "")
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)
            return int(dt.timestamp())
        except Exception:
            return 0

    for item in old_items:
        url = (item.get("url") or "").strip()
        if not url:
            continue
        item["epoch"] = safe_epoch(item)
        merged[url] = item

    for item in new_items:
        url = (item.get("url") or "").strip()
        if not url:
            continue
        item["epoch"] = safe_epoch(item)

        if url not in merged:
            merged[url] = item
            continue

        if item["epoch"] >= merged[url]["epoch"]:
            if not item.get("thumb") and merged[url].get("thumb"):
                item["thumb"] = merged[url]["thumb"]
            merged[url] = item

    result = list(merged.values())
    result.sort(key=lambda x: int(x.get("epoch", 0)), reverse=True)

    if MAX_STORED_ITEMS > 0:
        result = result[:MAX_STORED_ITEMS]

    log(f"🔀 병합 완료 / 기존 {len(old_items)} + 신규 {len(new_items)} -> 최종 {len(result)}")
    return result


def upload_to_kv(data: list[dict]) -> bool:
    if not CF_API_TOKEN or not CF_ACCOUNT_ID or not CF_KV_ID:
        log("🚨 Cloudflare 환경변수(CF_API_TOKEN / CF_ACCOUNT_ID / CF_KV_ID)가 비어 있습니다.")
        return False

    if not data and not ALLOW_EMPTY_UPLOAD:
        log("⚠️ 수집 결과가 0건이라 KV를 덮어쓰지 않습니다. (ALLOW_EMPTY_UPLOAD=false)")
        return False

    key = quote(CF_KV_KEY, safe="")
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/{key}"
    headers = {
        "Authorization": f"Bearer {CF_API_TOKEN}",
        "Content-Type": "application/json; charset=utf-8",
    }

    payload = json.dumps(data, ensure_ascii=False).encode("utf-8")

    try:
        res = requests.put(url, headers=headers, data=payload, timeout=REQUEST_TIMEOUT)
        if res.status_code == 200:
            log(f"✨ KV 업로드 성공 / key={CF_KV_KEY} / items={len(data)}")
            return True

        log(f"⚠️ KV 업로드 실패 {res.status_code}: {res.text}")
        return False

    except Exception as exc:
        log(f"❌ KV 업로드 예외: {exc}")
        return False


def main() -> int:
    new_items = crawl_ruliweb()
    old_items = fetch_existing_from_kv()
    merged_items = merge_items(old_items, new_items)
    ok = upload_to_kv(merged_items)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
