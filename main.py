import os
import json
import requests
from datetime import datetime

# 1. 깃허브 금고(Secrets)에서 클라우드플레어 API 토큰을 자동으로 불러옵니다.
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")

# 2. 아까 메모장에 적어둔 주소 2개를 아래 따옴표 안에 넣어주세요!
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

def get_community_data():
    """실제 크롤링 로직이 들어갈 자리 (우선 테스트용 가짜 데이터 생성)"""
    print("데이터 수집 시작...")
    
    # 나중에 여기에 BeautifulSoup을 이용한 실제 20개 사이트 크롤링 코드가 들어갑니다.
    dummy_data = [
        {"site": "디시인사이드", "title": "테스트 게시글 1", "thumb": "https://via.placeholder.com/150", "date": str(datetime.now())},
        {"site": "루리웹", "title": "테스트 게시글 2", "thumb": "https://via.placeholder.com/150", "date": str(datetime.now())}
    ]
    return dummy_data

def upload_to_kv(data):
    """수집한 데이터를 클라우드플레어 KV 창고에 'latest.json'이라는 이름으로 덮어쓰기"""
    print("Cloudflare KV에 데이터 업로드 중...")
    
    # KV 업로드 API 주소 조합
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    
    headers = {
        "Authorization": f"Bearer {CF_API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    # PUT 방식으로 데이터 전송
    response = requests.put(url, headers=headers, data=json.dumps(data))
    
    if response.status_code == 200:
        print("✅ 클라우드플레어 KV 업로드 성공!")
    else:
        print(f"❌ 업로드 실패: {response.text}")

if __name__ == "__main__":
    data = get_community_data()
    upload_to_kv(data)
