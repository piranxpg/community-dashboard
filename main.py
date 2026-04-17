import os
import json
import requests
from bs4 import BeautifulSoup
from datetime import datetime

# 1. 설정값 (팀장님의 실제 ID를 꼭 다시 넣어주세요!)
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def crawl_dcinside():
    """디시인사이드 실시간 베스트"""
    url = "https://www.dcinside.com/"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
    try:
        res = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        # 메인 하단 실베 리스트 타겟팅
        for li in soup.select('.rank_best li'):
            title_el = li.select_one('.txt_box p')
            if title_el:
                title = title_el.text.strip()
                link = li.select_one('a')['href']
                items.append({"site": "디시", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        print(f"디시인사이드: {len(items)}개 수집 완료")
        return items
    except Exception as e:
        print(f"디시 크롤링 에러: {e}")
        return []

def crawl_ruliweb():
    """루리웹 베스트"""
    url = "https://m.ruliweb.com/"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        res = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        # 모바일 베스트 목록 타겟팅
        for a in soup.select('.best_list .list_body a.subject')[:10]:
            title = a.text.strip()
            link = a['href']
            items.append({"site": "루리웹", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        print(f"루리웹: {len(items)}개 수집 완료")
        return items
    except Exception as e:
        print(f"루리웹 에러: {e}")
        return []

def upload_to_kv(data):
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    headers = {
        "Authorization": f"Bearer {CF_API_TOKEN}",
        "Content-Type": "application/json"
    }
    response = requests.put(url, headers=headers, data=json.dumps(data, ensure_ascii=False))
    if response.status_code == 200:
        print("✅ 클라우드플레어 KV 업로드 성공!")
    else:
        print(f"❌ 업로드 실패: {response.text}")

if __name__ == "__main__":
    final_data = []
    # 여러 사이트 데이터를 합칩니다.
    final_data.extend(crawl_dcinside())
    final_data.extend(crawl_ruliweb())
    
    if len(final_data) > 0:
        upload_to_kv(final_data)
    else:
        print("🚨 모든 사이트에서 데이터를 가져오지 못했습니다. 선택자를 확인하세요.")
