# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

분석 스킬: `analyze-cause`(CLAUDE.md 「이번 작업」). 문제 3 담당 서브에이전트의 보고를 메인 대화가 옮겨 적었다. 코드는 고치지 않았다. 요약은 `harness/CONTRACT-3.md` 「문제 기록」 · 「영향 범위」 표에 있다.

## 결론

같은 함수 `reservations/views.py:reservation_new`의 서로 다른 두 줄이 별개의 원인이다: (1) 51줄 요일 번호 체계 불일치, (2) 66줄 한도 합산이 시각까지 같은 예약만 센다. 고칠 파일은 `reservations/views.py` 1개다.

## 코드 추적

- 주소 `/reservations/new/`: `reservations/urls.py:8` → `reservations/views.py:18 reservation_new`(이 뷰를 쓰는 곳은 이 한 곳뿐).
- 템플릿: `templates/reservations/new.html`(폼과 오류 문구, 23줄에서 `_status.html` 포함), 성공하면 `done.html`.
- 입력 해석 `views.py:30-39`, 서울 시각 변환 `:41-43`(`TIME_ZONE=Asia/Seoul`, `USE_TZ=True`, `settings.py:59,61`).
- 규칙 판단 `:47-70`(우선순위 순서): RP5(47) → RP4(49) → RP1(51) → RP2(58) → RP3(60) → RP6(63-70). 저장 · 알림 `:77-84`.
- 「예약 현황」 표는 `reservations/status.py:15-40 daily_status`(표시 전용, `timezone.localtime(...).date()`로 날짜를 묶는다 `:25`, 판단에는 쓰이지 않는다).
- 휴무 요일은 `reservations/models.py:14 closed_weekday`(0=월 … 6=일), 본점은 `flow.py:5`에서 0.

## 세 증상 대조

**원인 A — `views.py:51`** `int(pickup_date.strftime("%w")) == setting.closed_weekday`
- `%w`는 0=일, 1=월 … 6=토이고 `closed_weekday`는 0=월 … 6=일이라 번호 체계가 다르다.
- 월요일 픽업: %w=1, 휴무=0 → 같지 않아 휴무 분기를 건너뛰고 받아진다(증상 1).
- 일요일 픽업: %w=0, 휴무=0 → 같아서 거절된다(증상 2).
- 거절 문구가 「월요일」인 것은 `:52`의 `WEEKDAYS[setting.closed_weekday]`가 `WEEKDAYS[0]`이기 때문이다(문구 코드는 정상, 조건만 틀림).
- 「요일을 하루 밀려 판단」은 코드로 확인됐다(일요일 → 월요일 번호, 월요일 → 화요일 번호). 다른 요일은 %w가 2~6이라 0과 같을 일이 없어 우연히 맞는다.

**원인 B — `views.py:65-68`** `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`
- `pickup_at=pickup_at`은 시각까지 같은 예약만 더한다. 규칙 RP6은 같은 날이면 시각이 달라도 더하는 것이다.
- 한도 12개인 호두 깜빠뉴: 11:00에 10개 요청 → already=0, 0+10=10 ≤ 12 통과. 12:00에 10개 요청 → already는 `pickup_at=12:00`인 행만 더하니 0, 10 ≤ 12 통과. 같은 날 저장 합계는 20이다(`status.py`는 날짜로 묶어 20 > 12 「한도 초과」로 보인다, `:39`).
- 재현 3행(11:00에 10개 + 12:00에 3개): 코드는 already=0이라 통과, 규칙대로면 10+3=13 > 12라 「남은 수량 2개」로 거절해야 한다. 4행(10+2=12)과 5행(다른 날)은 우연히 같다.
- 재현 표 5건 중 3건 다름(월요일 · 일요일 · 한도 3개)이 A와 B로 모두 설명된다.

## 한 원인인가 둘인가: 별개의 원인 둘

- 휴무 판단은 `:51-52`에서 `pickup_date`와 `closed_weekday`만 쓴다. 한도 판단은 `:63-70`에서 `DailyCapacity`와 `Reservation.pickup_at`만 쓴다.
- 서로 다른 `elif` 가지에 있고 같은 변수 · 계산을 지나지 않는다. 한쪽을 고쳐도 다른 쪽 증상은 그대로다. 같은 함수라 고칠 파일은 하나지만 줄은 둘이다. 두 줄을 모두 고쳐야 세 경우가 규칙대로 된다.

## 방법 두 가지

| | 방법 1 (추천): views.py 두 줄 수정 | 방법 2: 모델 · 표시 코드 쪽에서 맞춤 |
|---|---|---|
| 내용 | 51줄을 `pickup_date.weekday()`로, 66줄을 서울 시각 하루 범위(그날 00:00 이상 다음날 00:00 미만 aware 또는 `pickup_at__date=pickup_date`)로 바꾼다 | 휴무 요일 저장 체계를 %w로 바꾸고 seed · `label`을 맞추고, 한도는 `status.daily_status()` 집계로 판단한다 |
| 바꾸는 파일 | 1개 | 3개 이상(models · seeding · status · 마이그레이션 가능) |
| 화면 값 | 문구 · 우선순위 · 저장 · 알림이 그대로 | `label`(「월요일 휴무」)과 매장 목록 문구가 흔들릴 위험 |
| 제약 | 제약 1 · 2 · 3을 지킨다 | seed 수정은 금지, 표시용 코드에 판단을 섞는다 |
| 위험 | 서울 시각 기준(status.py와 같다) | 요일 체계가 둘로 갈라져 다시 어긋나기 쉽다 |

## 영향을 받는데 체크리스트(`notes/keep-3.md`)에 없는 기능

체크리스트에는 예시 한 줄(영업시간)뿐이다. 휴무 요일 판단(C1) · 한도 합산 판단(C2 · RP6) · RP2~RP5 · PRIO 판단 · 저장과 알림(OK) · 「예약 현황」 표(새 기능, `status.py` + `_status.html` — 검증 기준 「지킬 기능」 표에도 없다)가 해당한다. 이 기능도 테스트로 지켜야 한다.

## 공용 코드와 공유 자원

- `reservations/views.py`는 공용이 아니다(픽업 예약 화면만 실행한다).
- 설정 `RESERVATION_MAX_QUANTITY` · `MAX_DAYS` · `LAST_PICKUP_MINUTES` · `LEAD_HOURS` · `DEFAULT_DAILY_LIMIT` · `TIME_ZONE`. DB: 읽기 `catalog.Store` · `Product` · `PickupSetting` · `DailyCapacity` · `Reservation`, 쓰기 `Reservation` · `Notification`. 템플릿 `new.html` · `done.html` · `_status.html`. 세션 · 쿠키는 쓰지 않는다(CSRF 토큰만).

## 추측 (직접 확인하지 못한 것)

- 코드를 읽고 계산해 증상 세 개를 설명했다. 서버를 띄워 입력해 보지는 않았다(CONTRACT 재현 표와 계산이 일치하는 것으로 갈음).
- 66줄을 `pickup_at__date=pickup_date`로 바꿀 때 SQLite에서 서울 시각 기준 날짜 변환이 되는지는 확인하지 않았다. 수정 단계에서 테스트로 확인하고, 안전한 대안은 서울 aware 하루 범위 조건이다.
- 일요일 문구가 「월요일」인 것은 `WEEKDAYS[0]`을 읽고 판단했다.
