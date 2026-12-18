from . import slack
from .config import cfg
print("채널:", cfg.slack_channel, "/ 토큰 설정:", bool(cfg.slack_token))
try:
    ts = slack.post("👋 후추봇 연결 테스트예요. 이 메시지가 보이면 Slack 연결 성공!")
    print("[OK] 전송 성공 ts=", ts)
except Exception as e:
    print("[X]", e)
