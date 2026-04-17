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
    log("🔗 루리웹(PC버전) 고강도 수집 모드 가동...")
    # 모바일 대신 PC용 실시간 베스트 주소를 사용합니다.
    url = "https://bbs.ruliweb.com/best/all/now"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8"
    }
    try:
        res = requests.get(url, headers=headers, timeout=15)
        # 만약 차단당했다면 상태 코드가 200이 아닐 겁니다.
        if res.status_code != 200:
            log(f"⚠️ 루리웹 접속 거부 (상태코드: {res.status_code})")
            return []

        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        
        # PC버전 베스트 목록의 테이블 행(tr)을 찾습니다.
        rows = soup.select('tr.table_body')
        
        for row in rows[:15]:
            # 제목과 링크가 들어있는 태그 추출
            subject_el = row.select_one('a.subject')
            if not subject_el: continue
            
            title = subject_el.text.strip()
            link = subject_el['href']
            
            # 썸네일 추출 (이미지가 있는 경우)
            thumb = ""
            img_el = row.select_one('img.thumb')
            if img_el and img_el.has_attr('src'):
                thumb = img_el['src']
                if thumb.startswith('//'): thumb = 'https:' + thumb
            
            if title:
                items.append({
                    "site": "루리웹",
                    "title": title,
                    "url": link,
                    "thumb": thumb,
                    "date": str(datetime.now())
                })
        
        # 만약 위 방식이 실패했다면 최후의 수단: 모든 <a> 태그 중 베스트 게시글 패턴 찾기
        if not items:
            log("🔎 기본 선택자 실패, 정규 패턴 탐색 중...")
            for a in soup.find_all('a', href=True):
                if '/best/board/' in a['href'] and len(a.text.strip()) > 10:
                    items.append({
                        "site": "루리웹",
                        "title": a.text.strip(),
                        "url": a['href'],
                        "thumb": "",
                        "date": str(datetime.now())
                    })

        log(f"✅ 루리웹 {len(items)}개 최종 수집 성공")
        return items
    except Exception as e:
        log(f"❌ 루리웹 치명적 에러: {e}")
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
