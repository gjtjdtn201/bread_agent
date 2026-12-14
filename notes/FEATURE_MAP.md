# 기능 · 코드 · 테스트 매핑

고친 파일에서 다시 돌릴 테스트를 바로 찾는 표다. 한 행 = 기능 하나. 읽는 법과 쓰는 법은 CLAUDE.md의 「이름 규칙」 「ID 규칙」 · 「공통 규칙」의 테스트 선별 규칙을 따른다.

- 이 파일은 두 담당이 아니라 메인 대화가 한 번에 적는다(담당의 보고를 받아서).
- 문제 1은 테스트까지 채웠고, 문제 2 · 3은 원인 분석까지 한 기능 행이다(테스트 칸이 비어 있다). 테스트 칸이 빈 행(테스트 전 기능)은 ID 검사 테스트가 건너뛴다. 테스트를 만들면 칸을 채운다.
- 코드 칸은 `파일:함수`(템플릿은 `파일:줄`)다. 모든 화면이 실행하는 코드는 「공용」을 붙이고 아래 「공용 코드」 표에도 있다. 그 파일이 바뀌면 테스트를 전부 돌린다.
- 테스트 칸은 `테스트 ID → 테스트 이름`이다. 여러 개면 ` · `로 잇는다. 한 줄에 쓴다(검사 테스트가 그대로 읽는다).
- 검증 기준 번호 칸은 `문제 번호:표의 번호`다(`1:R3` = `harness/CONTRACT-1.md`의 R3). 문제마다 번호(C1 · G1)가 겹치므로 문제 번호를 붙인다.
- 문제 1의 테스트 파일(`catalog/tests/test_1_features.py` · `test_1_problem.py`)은 베이스라인 뒤 고치지 않으므로 테스트 위 주석에 ID가 없다. 매핑이 ID와 이름을 잇는다.
- 기능 번호는 DOMAIN별로 검증 기준의 「지킬 기능」 표 다음 「재현 테스트」 표 순서다. 문제 2 · 3의 행은 원인 분석 담당의 제안을 CONTRACT 표 순서로 확정했다.

## 기능 매핑

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_are_listed | 1:R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 → test_r2_order_by_category_then_name | 1:R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names · catalog/models.py:Product._prefetched · catalog/views.py:product_list · templates/catalog/product_list.html:23 | T-CATALOG-003-FUNC-001 → test_r3_ingredients_sorted_and_limited_to_three | 1:R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total · catalog/models.py:Product._prefetched · catalog/views.py:product_list · templates/catalog/product_list.html:24-25 | T-CATALOG-004-FUNC-001 → test_r4_stock_counts_open_stores_only | 1:R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다(목록 · 상세) | catalog/models.py:Product.rating_summary · catalog/models.py:Product._prefetched · catalog/views.py:product_list · catalog/shop_views.py:product_detail · templates/catalog/product_list.html:27 · templates/catalog/product_detail.html:21 | T-CATALOG-005-FUNC-001 → test_r5_rating_excludes_hidden_reviews · T-CATALOG-005-FUNC-002 → test_r5_detail_rating_matches_list | 1:R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html:19 · catalog/urls.py · catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | 1:R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-007-FUNC-001 → test_r7_changes_show_on_next_request | 1:R7 |
| F-CATALOG-008 | 상품 목록의 종류 칸에 그 상품의 종류 이름이 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html:20 | T-CATALOG-008-FUNC-001 → test_r8_category_column | 1:R8 |
| F-CATALOG-009 | 종류를 고르면 그 종류의 상품만 보인다 | catalog/views.py:product_list · catalog/views.py:category_nav | T-CATALOG-009-FUNC-001 → test_r9_category_filter | 1:R9 |
| F-CATALOG-010 | 상품 목록 제목 옆에 보이는 상품 수가 보이는 줄 수와 같다 | catalog/views.py:product_list · templates/catalog/product_list.html:5 | T-CATALOG-010-FUNC-001 → test_r10_row_count_matches_rows | 1:R10 |
| F-CATALOG-011 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:Product.ingredient_names · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-011-REG-001 → test_g1_query_count_does_not_grow_with_products | 1:G1 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/templatetags/member.py:member_price · catalog/templatetags/member.py:price_for · catalog/templatetags/member.py:member_rate · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/product_list.html:22 | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price_everywhere | 2:P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/templatetags/member.py:member_price · catalog/templatetags/member.py:price_for · catalog/templatetags/member.py:member_rate · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/product_list.html:22 · templates/catalog/product_detail.html:9 | T-PRICING-002-FUNC-001 → test_p2_gold_price_drops_under_ten_won | 2:P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/templatetags/member.py:price_for · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/cart.html:13 · templates/catalog/order_complete.html:12 | T-PRICING-003-FUNC-001 → test_p3_line_total_is_unit_times_quantity | 2:P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | catalog/templatetags/member.py:member_rate · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html:11 (공용) | T-PRICING-004-FUNC-001 → test_p4_banner_rate_matches_applied_rate | 2:P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/templatetags/member.py:price_for · catalog/shop_views.py:cart_view · catalog/shop_views.py:product_detail | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail | 2:C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | bakery/settings.py (공용) · catalog/templatetags/member.py:member_rate · catalog/templatetags/member.py:member_price · catalog/templatetags/member.py:price_for · catalog/shop_views.py · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html:11 (공용) | T-PRICING-006-REG-001 → test_g1_setting_change_follows_on_all_screens | 2:G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | bakery/settings.py (공용) · catalog/templatetags/member.py · catalog/shop_views.py · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_rate_is_read_in_one_place_and_not_hardcoded | 2:G2 |
| F-PRICING-008 | 목록 · 상세의 회원가 칸은 골드 등급에만 보인다(체크리스트 밖 영향 기능) | catalog/context_processors.py:member (공용) · templates/catalog/product_list.html:14,22 · templates/catalog/product_detail.html:9 | T-PRICING-008-FUNC-001 → test_p6_member_price_column_only_for_gold | 2:P6 |
| F-PRICING-009 | 주문하면 저장되는 주문 줄 금액은 화면의 단가 · 줄 금액과 같다(체크리스트 밖 영향 기능) | catalog/templatetags/member.py:price_for · catalog/shop_views.py:order_create | T-PRICING-009-FUNC-001 → test_p7_saved_order_lines_match_rules | 2:P7 |
| F-COMMON-001 | 머리글에서 회원 등급을 고르고, 메뉴에 장바구니 개수가 보인다(체크리스트 밖 영향 기능) | catalog/templatetags/member.py:member_rate · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html:6-7 (공용) · templates/partials/nav_extra.html:1 (공용) | T-COMMON-001-FUNC-001 → test_p5_tier_select_applies_to_next_screen · T-COMMON-001-FUNC-002 → test_p5_cart_count_in_menu | 2:P5 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_is_saved_with_one_notification | 3:OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_opening_hours_until_30_minutes_before_close | 3:RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_later | 3:RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | 3:RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | 3:RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new | T-PICKUP-006-FUNC-001 → test_rp6_daily_limit_counts_reservations_at_same_time_and_shows_remaining | 3:RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | 3:PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new | T-PICKUP-008-REG-001 → test_c1_closed_monday_rejected_and_sunday_accepted · T-PICKUP-008-REG-002 → test_c1_closed_weekday_follows_store_setting · T-PICKUP-008-REG-003 → test_c1_closed_day_message_beats_opening_hours_message | 3:C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_same_day_at_other_times · T-PICKUP-009-REG-002 → test_c2_default_limit_also_counts_same_day | 3:C2 |
| F-PICKUP-010 | 픽업 예약 화면 아래 「예약 현황」 표는 저장된 예약을 픽업 날짜별로 더하고 한도를 넘으면 「한도 초과」로 보인다(체크리스트 밖 영향 기능) | reservations/status.py:daily_status · templates/reservations/_status.html | T-PICKUP-010-FUNC-001 → test_st_status_table_sums_reservations_by_pickup_day | 3:ST |

## 공용 코드 — 모든 화면이 실행한다(바뀌면 테스트를 전부 돌린다)

| 코드(파일:함수) | 공용인 이유 |
|---|---|
| templates/base.html | 모든 화면이 이 틀을 쓴다(공용) |
| templates/partials/header_extra.html | 틀이 모든 화면의 머리글에 넣는다(공용) |
| templates/partials/nav_extra.html | 틀이 모든 화면의 메뉴에 넣는다(공용) |
| catalog/context_processors.py:member | 모든 화면의 템플릿에 회원 등급 · 장바구니 수를 넘긴다(공용) |
| bakery/settings.py | 모든 화면이 쓰는 설정(공용) |
| bakery/urls.py | 모든 주소가 여기서 시작한다(공용) |
