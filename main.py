import sys
import os

# 실행되자마자 강제로 로그를 출력하게 합니다.
print("!!! [DEBUG] 파이썬 스크립트 시작됨 !!!", flush=True)

try:
    import requests
    from bs4 import BeautifulSoup
    print("!!! [DEBUG] 라이브러리 로드 완료 !!!", flush=True)
except Exception as e:
    print(f"!!! [DEBUG] 라이브러리 로드 실패: {e} !!!", flush=True)

# 환경 변수 체크
token = os.environ.get("CF_API_TOKEN")
if token:
    print(f"!!! [DEBUG] API 토큰 확인됨 (길이: {len(token)}) !!!", flush=True)
else:
    print("!!! [DEBUG] API 토큰을 찾을 수 없습니다 !!!", flush=True)

print("!!! [DEBUG] 테스트 종료 !!!", flush=True)
