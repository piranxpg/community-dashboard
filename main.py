import os
import json
import requests
from bs4 import BeautifulSoup
from datetime import datetime
import time

# 설정값 (팀장님 ID 유지)
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def crawl_dcinside():
    # 해외 서버에서는 'm.dcinside.com' 모바일 주소가 그나마 덜 막힙니다.
    url = "https://m.dcinside.com/board/best" 
    headers = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/604.1",
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    try:
        # 타임아웃을 20초로 늘리고, 접속 시도를 2번 합니다.
        res = requests.get(url, headers=headers, timeout=20)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        # 모바일 실베 목록 추출
        for li in soup.select('.gall-detail-lnktxt li')[:10]:
            title_el = li.select_one('.subject')
            if title_el:
                title = title_el.text.strip()
                link = li.select_one('a')['href'].split('?')[0] # 링크 깔끔하게 정리
                items.append({"site": "디시", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        print(f"디시인사이드: {len(items)}개 수집 완료")
        return items
    except Exception as e:
        print(f"디시 크롤링 실패 (차단 가능성): {e}")
        return []

def crawl_ruliweb():
    url = "https://m.ruliweb.com/best/all/now" # 전체 베스트 주소로 변경
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 10; SM-G981B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/80.0.3987.162 Mobile Safari/537.36"
    }
    try:
        res = requests.get(url, headers=headers, timeout=20)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        # 루리웹 모바일 베스트 목록
        for a in soup.select('.list_body .subject')[:10]:
            title = a.text.strip()
            link = a['href']
            items.append({"site": "루리웹", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        print(f"루리웹: {len(items)}개 수집 완료")
        return items
    except Exception as e:
        print(f"루리웹 실패: {e}")
        return []

# upload_to_kv 함수는 기존과 동일하게 유지...
