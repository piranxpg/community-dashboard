import os, json, requests, sys, warnings
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from datetime import datetime, timedelta, timezone

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
sys.stdout.reconfigure(line_buffering=True)

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# [설정값]
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8" 

def crawl_google_news():
    log("🔗 구글 뉴스 수집 중...")
    try:
        res = requests.get("https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko", timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = [{"site": "뉴스", "title": item.title.text, "url": item.link.next_sibling.strip() if item.link else "#", "thumb": "", "date": str(datetime.now())} for item in soup.find_all('item')[:10]]
        log(f"✅ 뉴스 {len(items)}개 성공")
        return items
    except: return []

def crawl_ruliweb():
    KEYWORDS = [
        'ㅇㅎ', 'ㅎㅂ', '후방', '약후', 'nsfw', '수위', '🔞', 
        '피지컬', '몸매', '골반', '뒤태', '수영복', '비키니', '레깅스', '스타킹', '청순',
        '모델', '화보', '처자', '아이돌', '치어리더', '레이싱', '그라비아', '직캠', 'bj',
        'ㅗㅜㅑ', '눈정화', '눈호강', '지림', '움짤', '레전드'
    ]
    
    log("⏰ 루리웹 하이브리드(페이지 확장) 수집 가동...")
    
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    limit_time = now - timedelta(hours=12)
    
    session = requests.Session()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    filtered_items = []

    # [수정] 베스트 1페이지 + 일반 목록 1~3페이지를 탐색합니다.
    target_pages = [
        "https://bbs.ruliweb.com/community/board/300143/list?view=best",
        "https://bbs.ruliweb.com/community/board/300143/list?page=1",
        "https://bbs.ruliweb.com/community/board/300143/list?page=2",
        "https://bbs.ruliweb.com/community/board/300143/list?page=3"
    ]
    
    for url in target_pages:
        try:
            res = session.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, 'html.parser')
            links = soup.find_all('a', href=True)
            
            page_found = 0
            for a in links:
                href = a['href']
                if '/read/' in href and not 'comment' in href:
                    title = a.get_text(strip=True)
                    clean_title = title.replace(" ", "").lower()
                    if any(word in clean_title for word in KEYWORDS):
                        full_url = href if href.startswith('http') else "https://bbs.ruliweb.com" + href
                        
                        # 중복 제거
                        if any(item['url'] == full_url for item in filtered_items): continue
                        
                        thumb = ""
                        parent = a.find_parent('tr')
                        if parent:
                            img = parent.select_one('img.thumb')
                            if img and img.has_attr('src'):
                                thumb = "https:" + img['src'] if img['src'].startswith('//') else img['src']
                        
                        filtered_items.append({
                            "site": "루리웹(NSFW)",
                            "title": title,
                            "url": full_url,
                            "thumb": thumb,
                            "date": now.strftime("%m-%d %H:%M")
                        })
                        page_found += 1
            log(f"🔎 {url.split('page=')[-1] if 'page=' in url else 'best'} 분석 완료 ({page_found}건 발견)")
        except Exception as e:
            log(f"❌ 접속 에러: {e}")

    filtered_items.sort(key=lambda x: x['date'], reverse=True)
    log(f"✅ 최종 {len(filtered_items)}개 확보 성공")
    return filtered_items

def upload_to_kv(data):
    if not CF_KV_ID or "KV_ID" in CF_KV_ID:
        log("🚨 KV ID가 설정되지 않았습니다!")
        return

    log(f"📤 KV 업로드 시도 (데이터 {len(data)}개)...")
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json"}
    
    try:
        res = requests.put(url, headers=headers, data=json.dumps(data, ensure_ascii=False), timeout=15)
        if res.status_code == 200:
            log("✨ 대시보드 업데이트 성공!")
        else:
            log(f"⚠️ 업로드 실패 ({res.status_code}): {res.text}")
    except Exception as e:
        log(f"❌ KV 에러: {e}")

if __name__ == "__main__":
    # 구글 뉴스 10개 + 루리웹 필터링 결과를 합쳐서 보냅니다.
    results = crawl_google_news() + crawl_ruliweb()
    upload_to_kv(results)
