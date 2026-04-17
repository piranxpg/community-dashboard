import os
import json
import requests
from bs4 import BeautifulSoup
from datetime import datetime

# 설정값 (팀장님의 실제 ID로 채워주세요)
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def crawl_dcinside():
    """디시인사이드 실시간 베스트 크롤링"""
    url = "https://www.dcinside.com/"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        res = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        # 메인 페이지 실베 박스 추출 (사이트 구조에 따라 선택자는 바뀔 수 있음)
        for li in soup.select('.n_notice .list_wrap li')[:5]:
            title = li.select_one('.title').text.strip()
            link = li.select_one('a')['href']
            items.append({"site": "디시인사이드", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        return items
    except: return []

def crawl_ruliweb():
    """루리웹 핫딜/베스트 크롤링"""
    url = "https://m.ruliweb.com/"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        res = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        items = []
        for a in soup.select('.best_list .list_body a.subject')[:5]:
            title = a.text.strip()
            link = a['href']
            items.append({"site": "루리웹", "title": title, "url": link, "thumb": "", "date": str(datetime.now())})
        return items
    except: return []

def upload_to_kv(data):
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json"}
    response = requests.put(url, headers=headers, data=json.dumps(data, ensure_ascii=False))
    if response.status_code == 200: print("✅ 데이터 업데이트 성공!")
    else: print(f"❌ 실패: {response.text}")

if __name__ == "__main__":
    final_data = []
    final_data.extend(crawl_dcinside())
    final_data.extend(crawl_ruliweb())
    
    if final_data:
        upload_to_kv(final_data)
    else:
        print("수집된 데이터가 없습니다.")
