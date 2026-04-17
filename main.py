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
    # [업데이트] 마스터 키워드 리스트 (중복 제거 및 최적화)
KEYWORDS = [
    # 핵심 지표
    'ㅇㅎ', 'ㅎㅂ', '후방', '약후', 'nsfw', '수위', '🔞', 
    # 피지컬/의상
    '피지컬', '몸매', '골반', '뒤태', '수영복', '비키니', '레깅스', '스타킹', '청순',
    # 인물/직업
    '모델', '화보', '처자', '아이돌', '치어리더', '레이싱', '그라비아', '직캠', 'bj',
    # 감탄사/기타
    'ㅗㅜㅑ', '눈정화', '눈호강', '지림', '움짤', '레전드']
log("⏰ 루리웹 베스트/일반 하이브리드 수집 가동...")
    
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    limit_time = now - timedelta(hours=12)
    
    session = requests.Session()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    filtered_items = []

    # 2. 베스트 탭과 일반 탭을 모두 확인합니다.
    targets = [
        "https://bbs.ruliweb.com/community/board/300143/list?view=best", # 베스트 (고퀄리티)
        "https://bbs.ruliweb.com/community/board/300143/list"           # 일반 (실시간)
    ]
    
    for url in targets:
        try:
            res = session.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, 'html.parser')
            
            # 클래스에 의존하지 않고 모든 <a> 태그를 뒤집니다.
            links = soup.find_all('a', href=True)
            
            for a in links:
                href = a['href']
                # 게시글 읽기 주소 패턴만 골라냅니다.
                if '/read/' in href and not 'comment' in href:
                    title = a.get_text(strip=True)
                    
                    # 3. 키워드 검사 (공백 제거 후 비교하여 정확도 상승)
                    clean_title = title.replace(" ", "").lower()
                    if any(word in clean_title for word in KEYWORDS):
                        # 중복 제거
                        full_url = href if href.startswith('http') else "https://bbs.ruliweb.com" + href
                        if any(item['url'] == full_url for item in filtered_items): continue
                        
                        # 썸네일 찾기 (현재 링크의 부모 요소 주변 탐색)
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
            log(f"🔎 {url.split('view=')[-1] if 'view=' in url else 'general'} 분석 완료")
        except Exception as e:
            log(f"❌ 접속 에러: {e}")

    # 최신순 정렬
    filtered_items.sort(key=lambda x: x['date'], reverse=True)
    log(f"✅ 최종 {len(filtered_items)}개 확보 성공")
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
