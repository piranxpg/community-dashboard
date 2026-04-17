import os
import json
import requests
import sys
from bs4 import BeautifulSoup
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# 설정값
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def crawl_fmkorea():
    """에펨코리아 (해외 차단이 비교적 적음)"""
    log("🔗 에펨코리아 수집 시작...")
    url = "https://www.fmkorea.com/best"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        res = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        for li in soup.select('.li.li_best2_pop0'): # 인기글 리스트 선택자
            title_el = li.select_one('.title a')
            if title_el:
                title = title_el.text.strip()
                link = "https://www.fmkorea.com" + title_el['href']
                items.append({"site": "에펨코리아", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        log(f"✅ 에펨코리아 {len(items)}개 성공")
        return items[:10]
    except: return []

def crawl_google_news():
    """구글 뉴스 (확실한 데이터 확보용)"""
    log("🔗 구글 뉴스 수집 시작...")
    url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
    try:
        res = requests.get(url, timeout=10)
        soup = BeautifulSoup(res.text, 'xml') # RSS는 xml로 파싱
        items = []
        for item in soup.select('item')[:10]:
            items.append({
                "site": "뉴스",
                "title": item.title.text,
                "url": item.link.text,
                "thumb": "",
                "date": str(datetime.now())
            })
        log(f"✅ 구글 뉴스 {len(items)}개 성공")
        return items
    except: return []

def upload_to_kv(data):
    log("📤 KV 업로드 중...")
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json"}
    try:
        response = requests.put(url, headers=headers, data=json.dumps(data, ensure_ascii=False), timeout=15)
        if response.status_code == 200: log("✨ 최종 업데이트 완료!")
        else: log(f"⚠️ 오류: {response.status_code}")
    except Exception as e: log(f"❌ 실패: {e}")

if __name__ == "__main__":
    log("🚀 실전 수집 가동")
    all_data = []
    all_data.extend(crawl_fmkorea())
    all_data.extend(crawl_google_news())
    
    if all_data:
        upload_to_kv(all_data)
    else:
        log("🚨 수집된 데이터가 없습니다.")
