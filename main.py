import os
import json
import requests
import sys
import warnings
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from datetime import datetime, timedelta

# 1. 환경 설정 및 경고 무시
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
sys.stdout.reconfigure(line_buffering=True)

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# 설정값 (팀장님 ID 유지)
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
    # 가장 확실한 핵심 키워드 3가지로 검색 (루리웹은 ㅇㅎ가 가장 많습니다)
    SEARCH_KEYWORDS = ['ㅇㅎ', '후방', '약후']
    log(f"🔍 루리웹 검색 모드 가동: {SEARCH_KEYWORDS}")
    
    from datetime import timezone
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    limit_time = now - timedelta(hours=12)
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    filtered_items = []

    for kw in SEARCH_KEYWORDS:
        # 검색 결과 페이지 주소 (제목 검색)
        url = f"https://bbs.ruliweb.com/community/board/300143/list?search_type=subject&search_key={kw}"
        try:
            res = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, 'html.parser')
            rows = soup.select('tr.table_body')
            
            log(f"🔎 키워드 '{kw}' 검색 결과 분석 중...")
            
            for row in rows:
                if 'notice' in row.get('class', []): continue # 공지 제외
                
                time_el = row.select_one('td.time')
                if not time_el: continue
                time_str = time_el.text.strip()
                
                try:
                    # 시간/날짜 파싱 및 12시간 필터링
                    if ':' in time_str:
                        h, m = map(int, time_str.split(':'))
                        post_time = now.replace(hour=h, minute=m, second=0, microsecond=0)
                        if post_time > now: post_time -= timedelta(days=1)
                    else:
                        post_time = datetime.strptime(time_str, "%Y.%m.%d").replace(tzinfo=kst)
                    
                    if post_time < limit_time:
                        continue # 12시간 넘은 건 패스

                    subject_el = row.select_one('a.subject')
                    title = subject_el.text.strip()
                    
                    # 중복 수집 방지 (동일 URL 체크)
                    if any(item['url'] == subject_el['href'] for item in filtered_items):
                        continue

                    thumb = ""
                    img_el = row.select_one('img.thumb')
                    if img_el and img_el.has_attr('src'):
                        thumb = "https:" + img_el['src'] if img_el['src'].startswith('//') else img_el['src']
                        
                    filtered_items.append({
                        "site": "루리웹(NSFW)",
                        "title": title,
                        "url": subject_el['href'],
                        "thumb": thumb,
                        "date": post_time.strftime("%m-%d %H:%M")
                    })
                except: continue
        except Exception as e:
            log(f"❌ '{kw}' 검색 중 에러: {e}")

    # 최신순 정렬
    filtered_items.sort(key=lambda x: x['date'], reverse=True)
    log(f"✅ 최종 {len(filtered_items)}개의 검색 결과 확보 완료!")
    return filtered_items
    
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
    # 이제 이름이 정확히 crawl_ruliweb 입니다!
    results.extend(crawl_google_news())
    results.extend(crawl_ruliweb())
    
    if results:
        upload_to_kv(results)
    else:
        log("🚨 수집된 데이터가 없습니다.")
