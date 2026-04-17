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

def crawl_ruliweb():
    # 1. 타겟 키워드 설정 (팀장님이 원하시는 필터링 목록)
    KEYWORDS = ['후방', 'ㅎㅂ', 'ㅇㅎ', '약후', 'nsfw', '피지컬', '몸매']
    
    log("🔗 루리웹 유머게시판(베스트) 필터링 수집 가동...")
    
    # 루리웹 유머 게시판 베스트 주소
    url = "https://bbs.ruliweb.com/community/board/300143/list?view=best"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        res = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        
        # 게시판의 각 행(tr)을 가져옵니다.
        rows = soup.select('tr.table_body')
        
        for row in rows:
            subject_el = row.select_one('a.subject')
            if not subject_el: continue
            
            title = subject_el.text.strip()
            link = subject_el['href']
            
            # 2. 핵심 로직: 제목에 키워드가 포함되어 있는지 검사
            # (대소문자 구분 없이 확인하기 위해 lower() 사용)
            if any(word in title.lower() for word in KEYWORDS):
                thumb = ""
                img_el = row.select_one('img.thumb')
                if img_el and img_el.has_attr('src'):
                    thumb = img_el['src']
                    if thumb.startswith('//'): thumb = 'https:' + thumb
                
                items.append({
                    "site": "루리웹(필터)",
                    "title": title,
                    "url": link,
                    "thumb": thumb,
                    "date": str(datetime.now())
                })
        
        log(f"✅ 필터링 결과: {len(items)}개의 '후방 주의' 게시글 발견")
        return items
    except Exception as e:
        log(f"❌ 루리웹 필터링 수집 에러: {e}")
        return []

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
