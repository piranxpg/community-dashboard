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
    KEYWORDS = ['후방', 'ㅎㅂ', 'ㅇㅎ', '약후', 'nsfw', '피지컬', '몸매', '수영복', '비키니', 'ㅗㅜㅑ', '눈정화', '모델']
    log("⏰ 최근 12시간 이내의 '후방 주의' 게시글 탐색 시작 (최대 3페이지)")
    
    # 1. 한국 시간(KST) 강제 설정 (UTC+9)
    from datetime import timezone
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    limit_time = now - timedelta(hours=12)
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    filtered_items = []
    
    for page in range(1, 4):
        url = f"https://bbs.ruliweb.com/community/board/300143/list?page={page}"
        try:
            res = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, 'html.parser')
            rows = soup.select('tr.table_body')
            
            if not rows: break
            log(f"📄 {page}페이지 분석 중...")
            
            for row in rows:
                # [수정] 공지사항 건너뛰기
                # 루리웹 공지글은 id(번호) 칸에 '공지'라고 적혀 있거나 별도의 클래스가 있습니다.
                id_el = row.select_one('td.id')
                if id_el and '공지' in id_el.text:
                    continue # 공지사항은 시간 체크 안 하고 패스!

                time_el = row.select_one('td.time')
                if not time_el: continue
                time_str = time_el.text.strip()
                
                try:
                    # 시간 데이터 파싱
                    if ':' in time_str:
                        h, m = map(int, time_str.split(':'))
                        # 오늘 날짜에 KST 시간 적용
                        post_time = now.replace(hour=h, minute=m, second=0, microsecond=0)
                        # 만약 post_time이 미래라면 어제 시간으로 간주
                        if post_time > now:
                            post_time -= timedelta(days=1)
                    else:
                        post_time = datetime.strptime(time_str, "%Y.%m.%d").replace(tzinfo=kst)
                    
                    # 2. 12시간 지났는지 엄격히 확인
                    if post_time < limit_time:
                        log(f"🛑 12시간 이전 게시물 도달 ({post_time.strftime('%H:%M')}), 탐색 종료.")
                        return filtered_items # 바로 함수 종료 및 결과 반환
                        
                    # 제목 키워드 필터링
                    subject_el = row.select_one('a.subject')
                    title = subject_el.text.strip()
                    if any(word in title.lower() for word in KEYWORDS):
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
            log(f"❌ 에러: {e}")
            break

    log(f"✅ 최종 {len(filtered_items)}개의 보물 확보 완료!")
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
