import os
import json
import requests
import sys
import warnings
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from datetime import datetime

# 1. XML 관련 경고 무시 설정 (로그 깔끔화)
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
sys.stdout.reconfigure(line_buffering=True)

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# 설정값
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def crawl_google_news():
    log("🔗 구글 뉴스 수집 중...")
    url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
    try:
        res = requests.get(url, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        for item in soup.find_all('item')[:10]:
            items.append({
                "site": "뉴스",
                "title": item.title.text,
                "url": item.link.next_sibling.strip() if item.link else "#",
                "thumb": "",
                "date": str(datetime.now())
            })
        log(f"✅ 뉴스 {len(items)}개 성공")
        return items
    except: return []

def crawl_ruliweb_with_time():
    KEYWORDS = ['후방', 'ㅎㅂ', 'ㅇㅎ', '약후', 'nsfw', '피지컬', '몸매', '수영복', '비키니', 'ㅗㅜㅑ']
    log("⏰ 최근 12시간 이내의 '후방 주의' 게시글 수집을 시작합니다...")
    
    now = datetime.now()
    limit_time = now - timedelta(hours=12)
    
    all_filtered_items = []
    page = 1
    stop_scraping = False

    while not stop_scraping and page <= 5:  # 최대 5페이지까지만 탐색 (과부하 방지)
        url = f"https://bbs.ruliweb.com/community/board/300143/list?page={page}"
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        
        rows = soup.select('tr.table_body')
        if not rows: break
        
        log(f"📄 {page}페이지 분석 중...")
        
        for row in rows:
            # 1. 시간 데이터 파싱
            time_el = row.select_one('td.time')
            if not time_el: continue
            
            time_str = time_el.text.strip() # 예: "15:30" 또는 "2026.04.16"
            
            try:
                if ':' in time_str: # 오늘 올라온 글
                    hour, minute = map(int, time_str.split(':'))
                    post_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                else: # 날짜로 표시된 이전 글
                    post_time = datetime.strptime(time_str, "%Y.%m.%d")
                
                # 2. 12시간 지났는지 체크
                if post_time < limit_time:
                    stop_scraping = True # 12시간 이전 글을 만나는 순간 루프 종료 준비
                    continue 

                # 3. 키워드 필터링 진행
                subject_el = row.select_one('a.subject')
                title = subject_el.text.strip()
                if any(word in title.lower() for word in KEYWORDS):
                    all_filtered_items.append({
                        "site": "루리웹(12h)",
                        "title": title,
                        "url": subject_el['href'],
                        "thumb": "", # 썸네일 로직 추가 가능
                        "date": post_time.strftime("%Y-%m-%d %H:%M")
                    })
            except: continue
            
        page += 1
        
    log(f"✅ 총 {len(all_filtered_items)}개의 최근 게시글을 확보했습니다.")
    return all_filtered_items

def upload_to_kv(data):
    log(f"📤 KV 업로드 중... (총 {len(data)}개)")
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json"}
    try:
        res = requests.put(url, headers=headers, data=json.dumps(data, ensure_ascii=False), timeout=10)
        if res.status_code == 200: log("✨ 대시보드 업데이트 완료!")
        else: log(f"⚠️ 업로드 실패: {res.status_code}")
    except Exception as e: log(f"❌ 에러: {e}")

if __name__ == "__main__":
    results = []
    results.extend(crawl_google_news())
    results.extend(crawl_ruliweb())
    
    if results:
        upload_to_kv(results)
