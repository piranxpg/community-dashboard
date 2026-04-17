import os
import json
import requests
import sys
from bs4 import BeautifulSoup
from datetime import datetime

# [핵심] 출력이 쌓이지 않고 즉시 화면에 나오도록 강제 설정
sys.stdout.reconfigure(line_buffering=True)

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# 설정값 (팀장님 ID로 꼭 채워주세요!)
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def crawl_site(name, url, selector):
    log(f"🔗 {name} 수집 시도 중... (URL: {url})")
    headers = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15"}
    try:
        # timeout을 10초로 제한하여 무한 대기를 방지합니다.
        res = requests.get(url, headers=headers, timeout=10)
        if res.status_code != 200:
            log(f"⚠️ {name} 접속 실패 (상태코드: {res.status_code})")
            return []
            
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        
        # 주소가 RSS(xml)인지 일반 HTML인지 구분해서 파싱
        tags = soup.find_all('item') if 'rss' in url else soup.select(selector)
        
        for tag in tags[:10]:
            try:
                title = tag.title.text if tag.name == 'item' else tag.text.strip()
                link = tag.link.text if tag.name == 'item' else (tag['href'] if tag.has_attr('href') else "#")
                if not link.startswith('http'): 
                    base_url = "https://www.fmkorea.com" if "fmkorea" in url else ""
                    link = base_url + link
                
                items.append({"site": name, "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
            except: continue
            
        log(f"✅ {name} {len(items)}개 수집 성공")
        return items
    except Exception as e:
        log(f"❌ {name} 에러: {e}")
        return []

def upload_to_kv(data):
    log(f"📤 KV 업로드 시작 (데이터 개수: {len(data)}개)")
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json"}
    try:
        response = requests.put(url, headers=headers, data=json.dumps(data, ensure_ascii=False), timeout=10)
        if response.status_code == 200:
            log("✨ [최종 성공] 클라우드플레어 창고 업데이트 완료!")
        else:
            log(f"⚠️ [업로드 실패] {response.status_code}: {response.text}")
    except Exception as e:
        log(f"❌ KV 접속 에러: {e}")

if __name__ == "__main__":
    log("🚀 커뮤니티 대시보드 크롤러 가동")
    
    final_results = []
    
    # 1. 구글 뉴스 (성공 확률 99%)
    final_results.extend(crawl_site("뉴스", "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko", ""))
    
    # 2. 에펨코리아 (모바일 주소로 시도)
    final_results.extend(crawl_site("에펨", "https://m.fmkorea.com/best", "a.subject"))

    if final_results:
        upload_to_kv(final_results)
    else:
        log("🚨 수집된 데이터가 최종적으로 0개입니다. 종료합니다.")
