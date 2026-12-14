# 문제 2 코드 리뷰 (review-diff)

기준: `baseline-2` 뒤 diff. 리뷰는 이 대화를 모르는 `review-diff`가 했고, 저장은 수정 쪽(메인 대화)이 했다.

**리뷰 결과: 필수 수정 없음.** 범위, 기능 유지, 완료 조건을 모두 확인했다.

## 확인한 결과

1. **약속한 범위: 지켰다.**
   - `git diff baseline-2 --stat`로 바뀐 파일을 봤다. 앱 코드는 `catalog/context_processors.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html` 네 개다. 이것은 `harness/CONTRACT-2.md:36`의 「바꿀 파일」과 정확히 같다.
   - `notes/FEATURE_MAP.md`도 바뀌었다. `notes/`는 참여자가 쓰는 곳이라 범위 밖 변경이 아니다.
   - `bakery`, `harness`, `catalog/tests`는 `baseline-2` 이후 diff가 비어 있다. 설정값(`bakery/settings.py:69`)도 그대로 `{"basic": 0, "gold": 10}`이다(제약 3).
   - 이 단계에서 `[범위]` 줄은 보지 못했다. `--label` 없이 돌렸기 때문이다. 수정 쪽이 돌린 `check.py 2 --label after`의 `[범위]`는 「통과 — baseline-2 뒤 바꿀 파일 4개 중 4개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로」다.
2. **기능 유지: 통과했다.** `harness/check.py 2` 출력:
   - `[영향 범위] 바꿀 코드 6곳 → 영향을 받는 기능 10개 · 그중 테스트가 없는 기능 0개`
   - `[회귀 테스트] 7개 중 7개 통과`
   - `★ = 이번 수정의 영향을 받는 기능(검증 기준 「영향 범위」 표) — 7개 중 7개 통과`
   - `[그 밖의 테스트] test_2_ids.py — 3개 중 3개 통과`
3. **요청 완료: 채웠다.**
   - `[재현 테스트] 3개 중 3개 통과`: 장바구니 단가(C1), 할인율 설정 변경 시 다섯 화면 추종(G1), 설정 한 곳만 읽기(G2).
   - 상세, 장바구니, 주문이 모두 `price_for`를 부른다(`catalog/shop_views.py:17`, `:63`, `:82`). 목록은 필터 `member_price`를 그대로 쓴다. 이 필터와 `price_for`가 같은 계산을 한다(`member.py:19-27`).
   - 장바구니의 반올림과 주문의 버림이 하나의 버림으로 합쳐져 P2와 P3을 만족한다.
   - 배너는 `{{ member_rate }}`로 설정값을 읽는다(`header_extra.html:11`, `context_processors.py:13`). 그래서 P4를 만족한다.

## 제약 확인

- 제약 1과 2: `grep`으로 뷰와 템플릿에서 `0.9`나 `10%` 같은 하드코딩이 사라진 것을 확인했다. 설정을 읽는 곳은 `member.py:15`의 한 곳뿐이다.
- 제약 4: 템플릿 변경은 배너 문구의 숫자 부분 하나뿐이고, 표시 형식은 그대로다.
- 수정 원칙: 입력값에 맞춘 분기나 상수는 없다. `price_for`는 `member_rate(tier)`가 0이 아닐 때만 할인한다. 이는 일반 등급이 정가를 쓰게 하는 일반 규칙이다(P1).

## 지적 표

| 구분 | 파일:줄 | 문제 | 고칠 방법 |
|---|---|---|---|
| 필수 수정 | 없음 | | |
| 참고 | `catalog/templatetags/member.py:15` | 모르는 등급은 이제 `.get(tier, 0)`으로 할인 0이 된다. 베이스라인은 `[tier]`라 KeyError가 났다. 의도적인 방어로 보이고 요청과 충돌하지 않는다. | 조치 불필요 |
| 참고 | `catalog/context_processors.py:3` | 컨텍스트 프로세서가 템플릿태그 모듈에서 `member_rate`를 import한다. 동작은 맞지만 계산 부품이 `templatetags`에 있는 구조다. 문제 2 범위에서는 분석서의 방법 A대로이므로 그대로 둔다. | 조치 불필요 |

## 추측 (직접 확인하지 못한 것)

- `check.py 2 --label after`의 `[범위]`와 before/after 비교 줄은 리뷰어가 돌리지 않았다. 범위는 `git diff`로 직접 확인했다.
- 15%로 바꿨을 때의 동작은 G1 테스트가 통과한 것으로 갈음했고, 실제 설정을 바꿔 보지는 않았다(제약 3).
