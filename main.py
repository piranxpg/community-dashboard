import os
import json
import requests
import sys
from bs4 import BeautifulSoup
from datetime import datetime

# [중요] 출력 버퍼링을 제거하여 로그가 즉시 보이게 합니다.
sys.stdout.reconfigure(encoding='utf-8')

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# 설정값 (팀장님 ID로 꼭 채워주세요)
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
CF_ACCOUNT_ID = "30004ae152eccf899701379d0aab7ab6"
CF_KV_ID = "85afe835a37746c6b8d8ad2ecd72e1f8"

log("🚀 크롤러 엔진 가동 시작")

def crawl_test():
    """차단 여부 확인을 위한 구글 뉴스 테스트 (거의 안 막힘)"""
    log("🔗 단계 1: 구글 뉴스 접속 테스트 중...")
    url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
    try:
        res = requests.get(url, timeout=10)
        log(f"✅ 구글 접속 성공 (상태코드: {res.status_code})")
        return [{"site": "뉴스", "title": "시스템 정상 가동 중", "url": "#", "thumb": "", "date": str(datetime.now())}]
    except Exception as e:
        log(f"❌ 구글 접속 실패 (네트워크 차단 가능성): {e}")
        return []

def upload_to_kv(data):
    log("📤 단계 2: 클라우드플레어 KV 업로드 시도 중...")
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_KV_ID}/values/latest.json"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json"}
    try:
        response = requests.put(url, headers=headers, data=json.dumps(data, ensure_ascii=False), timeout=10)
        if response.status_code == 200:
            log("✨ [최종 성공] KV 창고 데이터 업데이트 완료!")
        else:
            log(f"⚠️ [업로드 오류] {response.status_code}: {response.text}")
    except Exception as e:
        log(f"❌ KV 접속 에러: {e}")

if __name__ == "__main__":
    # 일단 시스템이 작동하는지 보기 위해 테스트 데이터만 먼저 보냅니다.
    test_data = crawl_test()
    if test_data:
        upload_to_kv(test_data)
    else:
        log("🚨 데이터를 하나도 수집하지 못해 종료합니다.")
