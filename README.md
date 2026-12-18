# 🔥 후추AI 핫딜 (hotdeal_pepper)

토스쇼핑 쉐어링크 핫딜을 골라 카카오톡 오픈채팅방 「🔥후추AI 핫딜🔥」에 자동으로 올리는 프로젝트.

```
[PC 봇 bot/]  핫딜 고르기 → Slack #toss_check 에 가격 질문 + 본폰으로 토스 '가격 보기' 푸시
      ↓
[본폰 앱 price-app/]  푸시 감지 → (자동 또는 확인 팝업) → 토스 상품 화면에서 가격 읽기 → Slack 스레드에 "가격: 할인가 정가" 답장
      ↓
[PC 봇]  답장 받아서 → 부폰 카카오톡으로 게시 (uiautomator2)
```

## price-app/ — 본폰용 후추 가격봇 (Android, Java, 외부 라이브러리 없음)

- `NotifService` 토스 "쉐어링크" 푸시 감지. 자동 모드면 바로 열고, 아니면 `ConfirmActivity` 확인/취소 팝업
- `A11yService` 접근성으로 토스 상품 화면의 상품명·할인율·원가·판매가·단위가격 읽기 (아무것도 누르지 않음, 지문 인증은 사람이)
- `Slack` 봇 질문 스레드(상품명 앞 14자 일치 + "답장")를 찾아 `가격: 6900 14900` 답장
- `MainActivity` 실행/중지, 🤖 자동 토글, 권한 열기 버튼, 로그

### 다른 PC에서 빌드·설치
1. Android SDK(Android Studio) + JDK 17 설치
2. `price-app/slack.env.example` → `price-app/slack.env` 로 복사하고 `SLACK_BOT_TOKEN` 입력 (git에 안 올라감)
3. 본폰 USB 연결(USB 디버깅) 후 `price-app/1_build_install.bat` 더블클릭 → Gradle 8.7 자동 다운로드, 빌드, `adb install`
   - 설치 대상 시리얼은 `build_install.ps1` 의 `RFKL901BMQZ`
   - 결과는 `price-app/build_log.txt`
4. 폰에서: 알림 접근 허용 → 접근성 허용(막히면 앱 정보 ⋮ → 제한된 설정 허용) → ▶ 실행

## bot/ — PC 핫딜 봇 (Python)

- `hotdeal/runner.py` 메인 루프 (피크 시간 간격, 2~7시 휴식, 하루 상한)
- `sharelink.py` 쉐어링크 웹/Open API, `send_price_push` (가격 보기 푸시)
- `slack.py` 가격 질문/답장 수신, `manual.py` Slack `올려 링크 [가격]` 수동 게시
- `kakao.py` 부폰 카카오톡 전송, `compose.py` 글 형식, `store.py` SQLite 기록
- 설정: `bot/.env.example` → `bot/.env` (키는 직접 입력)
- 실행: `0_hotdeal_setup.bat` → `L_sharelink_login.bat`(최초 로그인) → `9_hotdeal_run.bat` / 재시작 `R_restart.bat`

> 지금 운영: 봇 + 부폰(R3CX30GACWF, 카톡 전송)은 기존 PC, 본폰 앱 개발은 다른 PC.
