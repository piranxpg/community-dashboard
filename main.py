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
    log("🔗 루리웹(베스트) 썸네일 포함 수집 시도...")
    url = "https://m.ruliweb.com/best/all/now"
    headers = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)"}
    try:
        res = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        
        # 루리웹의 베스트 리스트 단위로 반복
        for li in soup.select('.list_body li'):
            a = li.select_one('a.subject')
            if not a: continue
            
            title = a.text.strip()
            link = a['href']
            
            # 썸네일 이미지 찾기
            img_el = li.select_one('img.thumbnail') # 루리웹 모바일의 전형적인 썸네일 클래스
            thumb = ""
            if img_el and img_el.has_attr('src'):
                thumb = img_el['src']
                if thumb.startswith('//'): thumb = 'https:' + thumb
            
            if title and len(title) > 5:
                items.append({
                    "site": "루리웹",
                    "title": title,
                    "url": link if link.startswith('http') else "https://m.ruliweb.com" + link,
                    "thumb": thumb, # 이제 빈칸이 아닌 이미지 주소를 넣습니다!
                    "date": str(datetime.now())
                })
        
        log(f"✅ 루리웹 {len(items)}개 (썸네일 포함) 수집 성공")
        return items[:12]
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
