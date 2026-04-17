import os
import json
import requests
import sys
from bs4 import BeautifulSoup
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def crawl_fmkorea():
    log("🔗 에펨코리아(모바일) 접속 시도...")
    # 모바일 주소가 보안이 훨씬 허술합니다.
    url = "https://m.fmkorea.com/best"
    headers = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15"}
    try:
        res = requests.get(url, headers=headers, timeout=15)
        log(f"상태 코드: {res.status_code}")
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        # 가장 확실한 '제목' 태그들을 다 긁어모읍니다.
        for a in soup.select('a.hotdeal_var8, a.subject'): 
            title = a.text.strip()
            if title:
                link = "https://www.fmkorea.com" + a['href']
                items.append({"site": "에펨코리아", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        
        if not items: # 만약 선택자가 실패했다면 다른 시도
            for a in soup.find_all('a'):
                if 'best' in a.get('href', '') and len(a.text) > 10:
                    items.append({"site": "에펨", "title": a.text.strip(), "url": "https://fmkorea.com"+a['href'], "thumb": "", "date": str(datetime.now())})

        log(f"✅ 에펨코리아 {len(items)}개 발견")
        return items[:15]
    except Exception as e:
        log(f"❌ 에펨 에러: {e}")
        return []

def crawl_google_news():
    log("🔗 구글 뉴스(RSS) 접속 시도...")
    url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
    try:
        res = requests.get(url, timeout=15)
        # lxml 대신 기본 html.parser를 사용하여 호환성을 높입니다.
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        # RSS의 <item> 태그는 html.parser에서 그냥 태그로 인식됩니다.
        for item in soup.find_all('item')[:15]:
            title = item.find('title').text
            link = item.find('link').next_sibling.strip() if item.find('link') else "#"
            items.append({"site": "뉴스", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        log(f"✅ 구글 뉴스 {len(items)}개 발견")
        return items
    except Exception as e:
        log(f"❌ 뉴스 에러: {e}")
        return []

# upload_to_kv 함수는 그대로 유지...
