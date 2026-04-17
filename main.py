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
CF_KV_ID = "여기에_KV_ID_입력"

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
    # 키워드 대폭 보강 (팀장님, 단어 하나에 일희일비하지 않게 그물을 넓혔습니다)
    KEYWORDS = ['ㅇㅎ', '후방', 'ㅎㅂ', '약후', 'nsfw', '피지컬', '몸매', '수영복', '비키니', 'ㅗㅜㅑ', '눈정화', '모델', '레이싱', '아이돌', '처자']
    log("⏰ 루리웹 유머 '일반 목록' 저인망 수집 가동 (최근 12시간 이내)")
    
    from datetime import timezone
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    limit_time = now - timedelta(hours=12)
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    filtered_items = []

    # 'view=best'를 제거한 일반 목록 주소입니다. (여기가 진짜 보물창고입니다)
    for page in range(1, 16): 
        url = f"https://bbs.ruliweb.com/community/board/300143/list?page={page}"
        try:
            res = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, 'html.parser')
            rows = soup.select('tr.table_body')
            
            if not rows: break
            log(f"📄 {page}페이지 분석 중...")
            
            for row in rows:
                # 1. 공지사항 무조건 패스 (td.id가 숫자가 아닌 경우)
                id_el = row.select_one('td.id')
                if not id_el or not id_el.text.strip().isdigit(): continue

                # 2. 시간 파싱
                time_el = row.select_one('td.time')
                if not time_el: continue
                time_str = time_el.text.strip()
                
                try:
                    if ':' in time_str: # 오늘 글
                        h, m = map(int, time_str.split(':'))
                        post_time = now.replace(hour=h, minute=m, second=0, microsecond=0)
                        if post_time > now: post_time -= timedelta(days=1)
                    else: # 이전 날짜 글
                        post_time = datetime.strptime(time_str, "%Y.%m.%d").replace(tzinfo=kst)
                    
                    # 12시간 필터링 (일반 목록은 페이지가 금방 넘어가므로 break 대신 continue로 15페이지까지 훑습니다)
                    if post_time < limit_time:
                        continue 

                    # 3. 제목 추출 및 키워드 매칭
                    subject_el = row.select_one('a.subject')
                    if not subject_el: continue
                    # 댓글 수 태그 등이 포함될 수 있으므로 get_text()로 제목만 깔끔하게 가져옵니다.
                    title = subject_el.get_text(strip=True)
                    
                    if any(word in title.lower() for word in KEYWORDS):
                        link = subject_el['href']
                        thumb = ""
                        img_el = row.select_one('img.thumb')
                        if img_el and img_el.has_attr('src'):
                            src = img_el['src']
                            thumb = "https:" + src if src.startswith('//') else src
                            
                        filtered_items.append({
                            "site": "루리웹(NSFW)",
                            "title": title,
                            "url": link,
                            "thumb": thumb,
                            "date": post_time.strftime("%m-%d %H:%M")
                        })
                except: continue
                
        except Exception as e:
            log(f"❌ {page}페이지 에러: {e}")
            break

    # 중복 제거 (URL 기준) 및 최신순 정렬
    unique_results = {item['url']: item for item in filtered_items}.values()
    sorted_results = sorted(unique_results, key=lambda x: x['date'], reverse=True)
    
    log(f"✅ 최종 {len(sorted_results)}개의 보물 확보 완료!")
    return sorted_results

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
