# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

분석 스킬: `analyze-cause`(CLAUDE.md 「이번 작업」). 문제 2 담당 서브에이전트의 보고를 메인 대화가 옮겨 적었다. 코드는 고치지 않았다. 요약은 `harness/CONTRACT-2.md` 「문제 기록」 · 「영향 범위」 표에 있다.

## 결론

골드 회원가 계산과 할인율이 화면마다 따로 적혀 있다. 설정을 읽는 곳은 상세와 목록 필터뿐이고, 장바구니는 반올림, 주문은 버림으로 계산하며 둘 다 0.9를 직접 적었다. 배너도 「10%」를 직접 적었다. 15%로 바꾸려면 4곳을 고쳐야 한다.

## 코드 추적

- 주소는 `catalog/urls.py`가 정한다: 상세 `:10 → shop_views.product_detail`, 장바구니 `:12 → cart_view`, 주문 `:15 → order_create`, 주문 완료 `:16 → order_complete`.
- 목록: `catalog/views.py:product_list` → `templates/catalog/product_list.html:22`의 `{{ product.price|member_price:member_tier|won }}` → 필터 `catalog/templatetags/member.py:14-18`.
- 배너: `templates/base.html:57`이 `templates/partials/header_extra.html`을 include하고, 그 `:11`에 「골드 회원 10% 할인」이 직접 적혀 있다.
- 회원 등급은 컨텍스트 프로세서 `catalog/context_processors.py:6-13`(`bakery/settings.py:43` 등록)이 모든 화면에 넘긴다.
- 설정: `bakery/settings.py:69` `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}`.

## 원인 후보와 잰 숫자 대조 (호두 깜빠뉴 정가 4,350원, `catalog/seeding.py:35`)

| 화면 | 코드 | 식 | 결과 | 측정 |
|---|---|---|---|---|
| 상세 | `shop_views.py:17-19` | rate=10 → `4350*90//100 = 3915`, `3915 − 3915%10` | 3,910원 | 3,910원 |
| 목록 | `member.py:16-18` | 같은 식 | 3,910원 | 3,910원 |
| 장바구니 | `shop_views.py:70` | `Decimal(4350*0.9).quantize(Decimal("1E1"), ROUND_HALF_UP)` = 3915 → 10 단위 반올림 | 3,920원(2개 합계 7,840원, `:73-74`) | 3,920원 / 7,840원 |
| 주문 | `shop_views.py:92` | `int(4350*0.9)//10*10 = 3915//10*10` | 3,910원(2개 7,820원, `:95`) | 7,820원 |

- 상세 3,910원과 장바구니 3,920원이 위 식에서 각각 나온다. 장바구니는 반올림, 주문은 버림이라 같은 3,915원이 다른 값이 된다.
- 15%로 덮어쓰면: 목록 · 상세는 `4350*85//100 = 3697 → 3690`으로 따라가고, 장바구니(`:70`) · 주문(`:92`) · 배너(`:11`)는 0.9와 10%가 고정이라 변하지 않는다. 측정의 `screens_now`와 맞다.
- 원인 후보 둘이 모두 숫자와 맞아 함께 원인으로 삼는다: (1) 장바구니 반올림과 주문 버림이 다르다(3,920 대 3,910), (2) 두 계산과 배너가 설정을 읽지 않고 숫자를 직접 적었다(15%에서 따라가지 않음).

## 15%로 바꿀 곳: 4곳

1. `bakery/settings.py:69` — 설정(운영팀이 바꾼다)
2. `catalog/shop_views.py:70` — 장바구니의 `0.9` 반올림
3. `catalog/shop_views.py:92` — 주문의 `0.9` 버림
4. `templates/partials/header_extra.html:11` — 배너의 `10%`

상세(`shop_views.py:17`)와 목록 필터(`member.py:16`)는 설정을 읽으므로 고칠 곳이 아니다. 하네스 측정과 같다(설정 참조 2곳, 하드코딩 3곳). 추가 발견: 상세 `shop_views.py:18-19`와 필터 `member.py:17-18`에 「10원 미만 버림」 식이 중복돼 있다(하드코딩 검사에는 안 걸린다).

## 방법 두 가지

| | 방법 A (추천) | 방법 B |
|---|---|---|
| 내용 | `member.py`의 `member_price`를 유일한 계산 · 설정 읽기 지점으로 삼고 할인율 반환 함수를 더한다. 뷰 3곳이 그 함수를 부르고, 배너는 컨텍스트 프로세서가 할인율을 넘겨 템플릿이 쓴다. | 새 `catalog/pricing.py`에 계산과 설정 읽기를 두고 필터 · 뷰 · 컨텍스트 프로세서 · 템플릿이 모두 쓴다. |
| 바꾸는 파일 | 4개 | 5개(새 파일 1) |
| 화면 값 | 그대로(제약 4) | 그대로 |
| 설정 참조 | 1곳(G2) | 1곳(G2) |
| 위험 | 뷰가 템플릿 필터 모듈을 import하는 층위가 어색하다 | 파일이 늘어난다 |

- 방법 A를 추천한다(파일이 적고 화면 값이 그대로). 두 방법 모두 설정값은 건드리지 않는다(제약 3).
- 일반 등급은 정가를 그대로 써야 하므로(P1), 뷰는 basic이면 함수를 부르지 않고 `product.price`를 쓴다(`member_price`는 할인율 0에도 10원 미만을 버린다).

## 영향을 받는데 체크리스트(`notes/keep-2.md`)에 없는 기능

머리글의 회원 등급 선택(`header_extra.html:6-7`) · 메뉴의 장바구니 개수(`nav_extra.html:1`) · 목록 · 상세의 회원가 칸 표시 여부(`product_list.html:14,22` · `product_detail.html:9`) · 주문 완료에 저장되는 주문 줄 금액(`OrderLine`). 이 기능도 테스트로 지켜야 한다.

## 공용 코드와 공유 자원

- 공용 코드: `catalog/context_processors.py:member` · `templates/partials/header_extra.html`(`notes/FEATURE_MAP.md`의 「공용 코드」). 바꾸면 테스트를 전부 돌린다. `shop_views.py` · `member.py`는 공용이 아니다.
- 공유 자원: 설정 `bakery/settings.py:69` · 세션 키 `member_tier` · `cart` · DB 테이블 `Order` · `OrderLine` · 컨텍스트 프로세서 `catalog.context_processors.member` · 템플릿 `base.html` · `header_extra.html` · `nav_extra.html`.

## 추측 (직접 확인하지 못한 것)

- 4350×0.9의 부동소수점 결과가 정확히 3915.0이라는 점은 실행하지 않고 측정값 일치로 확인했다.
- `shop_views.py:92`의 float 계산이 어떤 가격에서 1원 단위 오차를 내는지는 확인하지 못했다.
- 하네스 `APP_CODE`에 `catalog/pricing.py`가 있어 방법 B를 염두에 둔 것으로 보이나 추측이다.
