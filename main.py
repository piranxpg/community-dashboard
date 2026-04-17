import os, json, requests, sys, warnings
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from datetime import datetime, timedelta, timezone

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
sys.stdout.reconfigure(line_buffering=True)

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# [중요] ID와 토큰을 다시 한번 확인해주세요!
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
    KEYWORDS = ['ㅇㅎ', '후방', 'ㅎㅂ', '약후', 'nsfw', '피지컬', '몸매', '수영복', '비키니', 'ㅗㅜㅑ', '처자']
    log("⏰ 루리웹 유머게시판 고강도 진단 및 수집 시작...")
    
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    limit_time = now - timedelta(hours=12)
    
    # 세션을 사용해 접속 신뢰도를 높입니다.
    session = requests.Session()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://bbs.ruliweb.com/"
    }
    
    filtered_items = []
    
    for page in range(1, 11): # 일단 10페이지까지만
        url = f"https://bbs.ruliweb.com/community/board/300143/list?page={page}"
        try:
            res = session.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, 'html.parser')
            
            # [진단] 페이지 제목 확인 (차단 여부 체크)
            if page == 1:
                page_title = soup.title.text if soup.title else "제목 없음"
                log(f"🔎 접속 페이지 확인: {page_title.strip()}")
            
            # 클래스명 대신 '게시글 링크' 패턴으로 직접 접근
            # 루리웹 게시글 링크는 보통 /community/board/300143/read/... 형태입니다.
            links = soup.find_all('a', href=True)
            page_found = 0
            
            for a in links:
                href = a['href']
                if '/read/' in href and not 'comment' in href:
                    title = a.get_text(strip=True)
                    if any(word in title.lower() for word in KEYWORDS):
                        # 중복 방지
                        if any(item['url'] == href for item in filtered_items): continue
                        
                        filtered_items.append({
                            "site": "루리웹(NSFW)",
                            "title": title,
                            "url": href,
                            "thumb": "", 
                            "date": now.strftime("%m-%d %H:%M")
                        })
                        page_found += 1
            
            log(f"📄 {page}페이지 분석 완료 (매칭 {page_found}건)")
            
        except Exception as e:
            log(f"❌ {page}페이지 에러: {e}")
            break

    log(f"✅ 최종 {len(filtered_items)}개 확보")
    return filtered_items

def upload_to_kv(data):
    if not CF_KV_ID or "KV_ID" in CF_KV_ID:
        log("🚨 KV ID가 설정되지 않았습니다! 코드를 확인해주세요.")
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
    results = crawl_google_news() + crawl_ruliweb()
    upload_to_kv(results)
