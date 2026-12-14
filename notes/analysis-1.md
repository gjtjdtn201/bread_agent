# 문제 1 원인 분석 — 상품 목록이 상품 수에 비례해 느려진다

코드는 고치지 않았다. 근거는 `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「재현」 표(`harness/results/1/measure-repro.json`)와 직접 열어 본 코드다.

## 1. 왜 느린가

요청 `/products/` → `bakery/urls.py:5` → `catalog/urls.py:9` → `catalog.views.product_list` → `templates/catalog/product_list.html` → `catalog/models.py`의 `Product` 속성 순서로 따라갔다.

- `catalog/views.py:29` — `Product.objects.filter(is_active=True).order_by(...)`. 종류 · 재료 · 재고 · 리뷰를 미리 가져오지 않는다(`select_related` · `prefetch_related` 없음).
- 템플릿이 상품(행)마다 아래를 읽을 때마다 DB를 다시 묻는다.

| 템플릿 줄 | 읽는 값 | 코드 | 상품 1개당 쿼리 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | 외래키를 줄마다 따라간다 (`models.py:83`) | 1 |
| `product_list.html:23` | `product.ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` — `order_by`는 항상 새 쿼리 | 1 |
| `product_list.html:24` | `product.stock_total` | `models.py:62` `self.stocks.filter(...).aggregate(...)` — 항상 새 쿼리 | 1 |
| `product_list.html:27` | `product.rating_summary` **두 번**(클래스 판정 + 글자) | `models.py:68` `self.reviews.filter(...).aggregate(...)` — 호출할 때마다 새 쿼리 | 2 |
| 합계 | | | **5** |

- 상품과 무관한 쿼리: 목록 1(`views.py:29`, `products|length`가 한 번 평가해 두고 `for`가 그 결과를 재사용) + 종류 필터 칩 1(`category_nav`, `views.py:9`). `?category=`가 있으면 `get_object_or_404(Category)`(`views.py:33`)가 1개 더 든다.

**계산 = 측정**: 쿼리 수 = 5 × 상품 수 + 2 (종류 선택 시 + 3)

| 화면 | 상품 수 | 읽은 대로 계산 | 잰 값 |
|---|---|---|---|
| `?category=cake` | 20 | 5×20 + 3 = 103 | 103 |
| `?category=bread` | 120 | 5×120 + 3 = 603 | 603 |
| `/products/` | 600 | 5×600 + 2 = 3,002 | 3,002 |

세 곳이 모두 맞는다. 시간도 쿼리 수를 따라 늘었다(38.9 → 215.7 → 1,056.5ms). 원인은 **행마다 쿼리를 다시 내는 N+1**이다.

## 2. 어떻게 고치나 — 두 방법 비교

공통 제약: 페이지를 나누지 않고(제약 1), 화면 결과를 저장해 두지 않는다(제약 2, R7). 아래 두 방법 모두 요청마다 새로 읽으므로 둘 다 지킨다.

| | 방법 A — 뷰에서 미리 가져오고, 모델 속성이 미리 가져온 값을 쓴다 | 방법 B — 뷰에서 합계를 계산해 붙이고, 템플릿이 그 값을 쓴다 |
|---|---|---|
| 내용 | `views.py`: `select_related("category")` + `prefetch_related("ingredients", "stocks__store", "reviews")`. `models.py`: 세 속성이 미리 가져온 값이 있으면 그것으로 계산하고, 없으면 지금 쿼리를 그대로 쓴다 | `views.py`에 `annotate`(재고 합 · 리뷰 합 · 리뷰 수) + 재료 prefetch. 템플릿이 새 값을 읽고, 별점 반올림용 템플릿 필터를 더한다 |
| 바꿀 파일 | 2개: `catalog/models.py` · `catalog/views.py` | 3개 이상: `catalog/views.py` · `templates/catalog/product_list.html` · `catalog/templatetags/bakery_format.py` |
| 목록 쿼리 수 | 상품 수와 무관하게 약 6개(목록 1 + 종류 필터 1 + prefetch 4, 종류 선택 시 +1) | 약 4개 |
| 화면 값 위험 | 계산식은 그대로이고 읽는 곳만 바뀐다. 가나다순은 Python `sorted`가 SQLite 정렬과 같다(한글 가나다 음절은 코드 포인트 순 = UTF-8 바이트 순) | 재고와 리뷰를 함께 `annotate`하면 두 조인이 곱해져 합 · 개수가 부풀 수 있다(R4 · R5 위험). 별점 반올림(4.25 → 4.3)을 필터에서 다시 구현해야 하고 `models.rating_summary`와 규칙이 두 군데가 된다 |
| 상세 화면 | `rating_summary`를 상세 화면이 함께 쓴다 — 미리 가져온 값이 없을 때 지금과 같은 쿼리를 쓰므로 상세는 값 · 쿼리 모두 그대로 | 상세는 그대로(속성을 안 바꾼다) |

**추천: 방법 A.** 바꾸는 파일이 적고(2개 대 3개 이상), 계산식을 한 곳(`models.py`)에 두어 R3~R5의 값이 달라질 위험이 작다. 템플릿은 건드리지 않는다. 쿼리 수 목표(G1: 8개 이하 · 상품 수와 무관)에도 맞는다.

## 3. 영향 범위

바꿀 파일 둘: `catalog/models.py` · `catalog/views.py`.

| 바꿀 코드 | 영향을 받는 기능 | 근거 |
|---|---|---|
| `models.py:Product.ingredient_names` | 상품 목록의 주요 재료 칸 — 가나다순 3개 + 「외 N개」(R3) | `product_list.html:23` |
| `models.py:Product.stock_total` | 상품 목록의 재고 칸 — 영업 매장만 더하고 0이면 「품절」(R4) | `product_list.html:24` |
| `models.py:Product.rating_summary` | 상품 목록의 별점 칸(R5) | `product_list.html:27` |
| `models.py:Product.rating_summary` | **상품 상세의 리뷰 머리에 보이는 별점(R5)** — 함께 영향받는 다른 화면 | `product_detail.html:21` |
| `views.py:product_list` | 판매 중인 상품만 보이는 것(R1) · 종류 → 상품명 순서(R2) · 재고 · 리뷰를 바꾼 뒤 다음 요청에 바로 보이는 것(R7) | `views.py:29` · prefetch가 요청마다 새로 읽는지 확인 필요 |
| `views.py:product_list` | 종류 칸에 보이는 종류 이름(새 기능) · 종류 필터로 고른 종류만 보이는 것(새 기능) · 제목 옆 「N개」(새 기능) | `product_list.html:20` · `views.py:31-34` · `product_list.html:5` |

- 쓰는 곳을 검색한 결과, `ingredient_names` · `stock_total`은 `product_list.html`에서만, `rating_summary`는 목록과 상세에서만 쓴다. 홈 · 장바구니 · 주문 화면은 이 속성을 쓰지 않는다.
- 상세 화면의 재료 · 재고 · 리뷰 목록은 속성이 아니라 `shop_views.py:24-26`이 직접 읽는다 — 영향 없음.
- R6(상품명 링크)은 템플릿 줄 그대로라 바꿀 코드의 영향을 받지 않는다. 다만 지킬 기능 표에 있으므로 회귀로 함께 확인한다.

## 4. 건드리지 않을 파일

`templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/context_processors.py` · `catalog/templatetags/` · `catalog/urls.py` · `catalog/seeding.py` · `bakery/diagnostics.py` · `docs/` · `harness/` · 테스트와 제공 테스트 도구.

## 5. 지킬 기능 후보

- 지킬 기능 표의 R1~R7 전부(목록의 값과 순서를 그대로 두는 수정이므로 모두 회귀로 지킨다). 특히 ★: R3(3개와 4개 경계), R4(휴업 매장 제외 · 품절), R5(숨김 리뷰 제외 · 4.25 → 4.3 · 리뷰 없음), R7.
- **`notes/keep-1.md`에 없는 기능**(현재는 예시 한 줄뿐): 위 R3 · R4 · R5와 아래 「새 기능」 — 3단계에 체크리스트에 옮겨야 한다.
  - 상품 상세 화면의 리뷰 머리 별점(R5와 같은 속성, 다른 화면)
  - 상품 목록의 종류 칸 · 종류 필터 · 제목 옆 「N개」
  - 재고 · 리뷰를 바꾼 뒤 다음 요청에 바로 보이는 것(R7)
- 직접 확인하지 못한 것(추측): 미리 가져온 뒤 쿼리 수가 정확히 몇 개로 줄지는 고쳐서 `check.py 1 --label after`로 재야 안다. 위 「약 6개」는 prefetch 4개 + 기존 2개로 센 값이다.
