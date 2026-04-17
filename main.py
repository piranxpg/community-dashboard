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
    log("🔗 루리웹(베스트) 유연한 수집 모드 가동...")
    url = "https://m.ruliweb.com/best/all/now"
    headers = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15",
        "Referer": "https://m.ruliweb.com/"
    }
    try:
        res = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        
        # 1. 일단 모든 제목 링크(a.subject)를 다 찾습니다. (가장 안정적)
        links = soup.select('a.subject')
        
        # 만약 위 선택자가 안 먹히면 더 넓게 찾습니다.
        if not links:
            links = [a for a in soup.find_all('a', href=True) if '/best/board/' in a['href']]

        for a in links[:12]:
            title = a.text.strip()
            link = a['href']
            if not link.startswith('http'): link = "https://m.ruliweb.com" + link
            
            # 2. 썸네일 찾기 (링크 근처의 img 태그를 탐색)
            thumb = ""
            parent = a.find_parent() # 현재 링크의 부모 요소를 찾음
            if parent:
                img = parent.find('img') # 부모 요소 안에서 이미지 태그를 찾음
                if img and img.has_attr('src'):
                    thumb = img['src']
                    if thumb.startswith('//'): thumb = 'https:' + thumb
            
            if title and len(title) > 5:
                items.append({
                    "site": "루리웹",
                    "title": title,
                    "url": link,
                    "thumb": thumb,
                    "date": str(datetime.now())
                })
        
        log(f"✅ 루리웹 {len(items)}개 수집 성공 (썸네일 탐색 완료)")
        return items
    except Exception as e:
        log(f"❌ 루리웹 에러: {e}")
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
