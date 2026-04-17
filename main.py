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
    # 1. 키워드 확장 (이 단어들 중 하나만 걸려도 가져옵니다)
    KEYWORDS = ['ㅇㅎ', '후방', 'ㅎㅂ', '약후', 'nsfw', '피지컬', '몸매', '수영복', '비키니', 'ㅗㅜㅑ', '눈정화', '모델']
    log("⏰ 루리웹 유머 베스트 10페이지 저인망 수집 가동 (12시간 이내)")
    
    from datetime import timezone
    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    limit_time = now - timedelta(hours=12)
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
    filtered_items = []

    # 베스트 게시판은 글이 많으므로 10페이지까지 확인합니다.
    for page in range(1, 11):
        url = f"https://bbs.ruliweb.com/community/board/300143/list?view=best&page={page}"
        try:
            res = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, 'html.parser')
            rows = soup.select('tr.table_body')
            
            if not rows: break
            log(f"📄 {page}페이지 분석 중 (글 {len(rows)}개)...")
            
            old_post_count = 0 # 12시간 지난 글이 연속으로 몇 개 나오는지 체크

            for row in rows:
                # [강력 조치] 공지사항 무조건 패스
                num_el = row.select_one('td.id')
                if not num_el or not num_el.text.strip().isdigit(): 
                    continue # 번호가 숫자가 아니면(공지 등) 무시

                time_el = row.select_one('td.time')
                if not time_el: continue
                time_str = time_el.text.strip()
                
                try:
                    # 시간/날짜 파싱
                    if ':' in time_str: # 오늘 글 (15:30)
                        h, m = map(int, time_str.split(':'))
                        post_time = now.replace(hour=h, minute=m, second=0, microsecond=0)
                        if post_time > now: post_time -= timedelta(days=1)
                    else: # 날짜 글 (2026.04.17)
                        post_time = datetime.strptime(time_str, "%Y.%m.%d").replace(tzinfo=kst)
                    
                    # 12시간 필터링
                    if post_time < limit_time:
                        old_post_count += 1
                        if old_post_count > 5: # 연속으로 5개 이상 옛날 글이면 진짜 끝난 것
                            break
                        continue 
                    
                    old_post_count = 0 # 신선한 글을 만나면 카운트 리셋

                    # 제목 키워드 필터링
                    subject_el = row.select_one('a.subject')
                    title = subject_el.text.strip()
                    if any(word in title.lower() for word in KEYWORDS):
                        link = subject_el['href']
                        thumb = ""
                        img_el = row.select_one('img.thumb')
                        if img_el and img_el.has_attr('src'):
                            thumb = "https:" + img_el['src'] if img_el['src'].startswith('//') else img_el['src']
                            
                        filtered_items.append({
                            "site": "루리웹(NSFW)",
                            "title": title,
                            "url": link,
                            "thumb": thumb,
                            "date": post_time.strftime("%m-%d %H:%M")
                        })
                except: continue
            
            if old_post_count > 5: # 12시간 경계선을 넘었으므로 다음 페이지 안 봐도 됨
                log(f"🛑 12시간 경계선 도달. {page}페이지에서 수집을 마칩니다.")
                break
                
        except Exception as e:
            log(f"❌ {page}페이지 에러: {e}")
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
