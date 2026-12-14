"""문제 2 회귀 테스트 — 회원가가 고치기 전후 모두 규칙대로 보이는가.

정답은 docs/rules-2.md 로 계산한 값이다(지금 화면 값을 베끼지 않았다). 번호는 harness/CONTRACT-2.md 「지킬 기능」 표의 번호다.
장바구니의 골드 단가는 알려진 버그(C1)라 여기서 확인하지 않는다 — test_2_problem.py 가 지킨다.
"""

import re

from django.test import TestCase

from catalog.models import Order, OrderLine
from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

BANNER = "골드 회원 10% 할인"  # 규칙 P4: 설정 gold 10% 일 때의 문구


def shop(client, tier, items):
    """등급을 고르고 (상품, 수량)들을 담아 장바구니와 주문 완료 화면의 줄 · 합계를 읽는다. 끝에 주문을 하나 만든다."""
    set_tier(client, tier)
    client.post("/cart/clear/")
    for product, quantity in items:
        client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
    cart = client.get("/cart/").content.decode("utf-8")
    order_page = client.post("/order/", follow=True).content.decode("utf-8")

    def lines(html):
        return {r["slug"]: (r["unit_price"], r["line_total"]) for r in _rows(html, "data-line")}

    return {
        "cart_lines": lines(cart),
        "cart_total": _text(cart, "cart-total"),
        "order_lines": lines(order_page),
        "order_total": _text(order_page, "order-total"),
    }


class MemberPriceFeaturesTest(TestCase):
    def setUp(self):
        self.category = make_category("식빵", "bread")

    def product(self, price, name="호두 깜빠뉴"):
        return make_product(name, self.category, price=price)

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_everywhere(self):
        rows = [  # 정답 데이터셋 한 줄 = 한 행 (일반 등급 4,350원 2개는 규칙 P1로 계산한 줄 금액 8,700원까지 본다)
            ("basic", 4350, 2, {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "cart_line": "8,700원",
                                "cart_total": "8,700원", "order_unit": "4,350원", "order_total": "8,700원", "banner": ""}),
            ("gold", 4350, 2, {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),
            ("basic", 2995, 3, {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원",
                                "cart_total": "8,985원", "order_unit": "2,995원", "order_total": "8,985원", "banner": ""}),
        ]
        for tier, price, quantity, expected in rows:
            with self.subTest(tier=tier, price=price, quantity=quantity):
                # Given: 정가 상품
                product = self.product(price)
                # When: 등급을 고르고 목록 → 상세 → 장바구니 → 주문을 따라 한다
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)
                # Then: 화면에 보이는 금액 · 문구
                for key, value in expected.items():
                    self.assertEqual(seen[key], value, f"{tier} 정가 {price}원 {quantity}개: {key}")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_drops_under_ten_won(self):
        # 4,350 → 3,915 → 3,910(끝자리 버림) / 5,000 → 4,500(버릴 끝자리 없음) / 2,990 → 2,691 → 2,690(규칙 예시)
        for price, shown in [(4350, "3,910원"), (5000, "4,500원"), (2990, "2,690원")]:
            with self.subTest(price=price):
                # Given: 정가 상품
                product = self.product(price)
                # When: 골드로 목록 → 상세 → 장바구니 → 주문을 따라 한다
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")
                # Then: 목록 · 상세 · 주문에 보이는 회원가(장바구니 단가는 C1이 지킨다)
                self.assertEqual(seen["list"], shown, "목록")
                self.assertEqual(seen["detail"], shown, "상세")
                self.assertEqual(seen["order_unit"], shown, "주문 완료 단가")
                self.assertEqual(seen["order_total"], shown, "주문 완료 금액")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_total_is_unit_times_quantity(self):
        rows = [  # (등급, [(정가, 수량)], 장바구니 기대(None이면 확인 안 함), 주문 기대)
            # 골드 3,910원 × 2 = 7,820원 (장바구니의 골드 단가는 C1)
            ("gold", [(4350, 2)], None, {"lines": [("3,910원", "7,820원")], "total": "7,820원"}),
            # 골드 3,910 × 2 + 4,500 × 1 = 7,820 + 4,500 = 12,320원
            ("gold", [(4350, 2), (5000, 1)], None, {"lines": [("3,910원", "7,820원"), ("4,500원", "4,500원")], "total": "12,320원"}),
            # 일반 4,350 × 2 + 5,000 × 1 = 8,700 + 5,000 = 13,700원 (장바구니와 주문 모두)
            ("basic", [(4350, 2), (5000, 1)], {"lines": [("4,350원", "8,700원"), ("5,000원", "5,000원")], "total": "13,700원"},
             {"lines": [("4,350원", "8,700원"), ("5,000원", "5,000원")], "total": "13,700원"}),
        ]
        for tier, wanted, cart_expected, order_expected in rows:
            with self.subTest(tier=tier, items=wanted):
                # Given: 정가 상품들
                items = [(self.product(price, name=f"빵{i}"), quantity) for i, (price, quantity) in enumerate(wanted)]
                # When: 등급을 고르고 담아서 주문한다
                result = shop(self.client, tier, items)
                # Then: 줄 금액 · 합계
                slugs = [product.slug for product, _ in items]
                self.assertEqual([result["order_lines"][s] for s in slugs], order_expected["lines"], "주문 완료 줄")
                self.assertEqual(result["order_total"], order_expected["total"], "주문 완료 금액")
                if cart_expected:
                    self.assertEqual([result["cart_lines"][s] for s in slugs], cart_expected["lines"], "장바구니 줄")
                    self.assertEqual(result["cart_total"], cart_expected["total"], "장바구니 합계")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        # 할인율 10%인 골드 등급 → 「골드 회원 10% 할인」 (머리글은 모든 화면에 있으므로 여러 화면에서 본다)
        for url in ["/", "/products/", "/cart/"]:
            with self.subTest(url=url):
                # Given: 골드 등급
                set_tier(self.client, "gold")
                # When: 화면을 연다
                html = self.client.get(url).content.decode("utf-8")
                # Then: 배너 문구
                self.assertEqual(_text(html, "member-banner"), BANNER)
        with self.subTest(url="상세 · 실제 적용 금액"):
            product = self.product(4350)
            seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")
            # 배너 10% = 실제 적용: 4,350 × 90 ÷ 100 = 3,915 → 3,910원
            self.assertEqual((seen["banner"], seen["detail"]), (BANNER, "3,910원"))

    # 기능: 머리글에서 회원 등급을 고르고, 메뉴에 장바구니 개수가 보인다 (P5) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_p5_tier_select_applies_to_next_screen(self):
        for tier, label in [("gold", "골드"), ("basic", "일반")]:
            with self.subTest(tier=tier):
                # Given: 다른 등급으로 시작
                set_tier(self.client, "basic" if tier == "gold" else "gold")
                # When: 머리글에서 등급을 고른다
                set_tier(self.client, tier)
                # Then: 다음 화면의 머리글 선택과 화면 제목에 그 등급이 보인다
                html = self.client.get("/cart/").content.decode("utf-8")
                self.assertEqual(re.findall(r'<option value="(\w+)"\s+selected', html), [tier])
                self.assertIn(f"({label} 회원)", html)

    # 기능: 머리글에서 회원 등급을 고르고, 메뉴에 장바구니 개수가 보인다 (P5) · F-COMMON-001 · T-COMMON-001-FUNC-002
    def test_p5_cart_count_in_menu(self):
        # 담은 수량의 합: 없음 → 0 / 2개 → 2 / 2개 + 3개 → 5
        for quantities in [(), (2,), (2, 3)]:
            with self.subTest(quantities=quantities):
                # Given: 장바구니를 비우고 상품을 수량대로 담는다
                self.client.post("/cart/clear/")
                for i, quantity in enumerate(quantities):
                    self.client.post(f"/cart/add/{self.product(4000, name=f'담기{i}').slug}/", {"quantity": quantity})
                # When: 화면을 연다
                html = self.client.get("/products/").content.decode("utf-8")
                # Then: 메뉴의 장바구니 개수
                self.assertEqual(_text(html, "nav-cart"), f"장바구니 ({sum(quantities)})")

    # 기능: 목록 · 상세의 회원가 칸은 골드 등급에만 보인다 (P6) · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_p6_member_price_column_only_for_gold(self):
        for tier, visible in [("gold", True), ("basic", False)]:
            with self.subTest(tier=tier):
                # Given: 상품 하나와 등급
                product = self.product(4350)
                set_tier(self.client, tier)
                # When: 목록과 상세를 연다
                listing = self.client.get(f"/products/?category={self.category.slug}").content.decode("utf-8")
                detail = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
                # Then: 회원가 칸이 골드에만 있고, 정가 칸은 늘 있다
                row = next(r for r in read_rows(listing) if r["slug"] == product.slug)
                self.assertEqual("member_price" in row, visible, "목록의 회원가 칸")
                self.assertEqual("회원가" in listing, visible, "목록 머리글의 회원가 칸")
                self.assertEqual('id="member-price"' in detail, visible, "상세의 회원가")
                self.assertEqual(row["price"], "4,350원")
                self.assertEqual(_text(detail, "list-price"), "4,350원")

    # 기능: 주문하면 저장되는 주문 줄 금액은 화면의 단가 · 줄 금액과 같다 (P7) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p7_saved_order_lines_match_rules(self):
        rows = [  # (등급, [(정가, 수량)], [(단가, 줄 금액)], 주문 금액) — 규칙으로 계산한 값
            ("gold", [(4350, 2)], [(3910, 7820)], 7820),  # 3,915 → 3,910 × 2 = 7,820
            ("gold", [(4350, 2), (5000, 1)], [(3910, 7820), (4500, 4500)], 12320),
            ("basic", [(4350, 2)], [(4350, 8700)], 8700),
        ]
        for tier, wanted, lines, total in rows:
            with self.subTest(tier=tier, items=wanted):
                # Given: 정가 상품들
                items = [(self.product(price, name=f"저장{i}"), quantity) for i, (price, quantity) in enumerate(wanted)]
                # When: 등급을 고르고 담아서 주문한다
                shop(self.client, tier, items)
                # Then: 저장된 주문과 주문 줄
                order = Order.objects.order_by("-id").first()
                self.assertEqual((order.tier, order.total), (tier, total))
                saved = {line.product_id: (line.unit_price, line.line_total) for line in OrderLine.objects.filter(order=order)}
                self.assertEqual([saved[product.id] for product, _ in items], lines)
