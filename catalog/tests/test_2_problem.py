"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다(고치기 전에는 실패가 정상).

번호는 harness/CONTRACT-2.md 「재현 테스트」 표의 번호다. 금액은 docs/rules-2.md 로 계산한 값이다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


def walnut_campagne(slug="walnut-campagne"):
    return make_product("호두 깜빠뉴", make_category("식빵", "bread"), price=4350, slug=slug)


class MemberPriceProblemTest(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail(self):
        # Given: 정가 4,350원 상품
        product = walnut_campagne()
        # When: 골드로 2개를 담아 주문까지 따라 한다
        seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")
        # Then: 4,350 × 90 ÷ 100 = 3,915 → 3,910원, 2개 = 7,820원이고 장바구니가 상세 · 주문과 같다
        self.assertEqual(seen["detail"], "3,910원", "상세 회원가")
        self.assertEqual(seen["cart_unit"], seen["detail"], f"장바구니 단가 {seen['cart_unit']} ≠ 상세 회원가 {seen['detail']}")
        self.assertEqual(seen["cart_total"], seen["order_total"], f"장바구니 합계 {seen['cart_total']} ≠ 주문 금액 {seen['order_total']}")
        self.assertEqual(seen["cart_total"], "7,820원", "합계 = 3,910 × 2")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_setting_change_follows_on_all_screens(self):
        # Given: 정가 4,350원 상품, 할인율을 이 테스트 안에서만 15%로 덮어쓴다
        product = walnut_campagne()
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When: 골드로 2개를 담아 주문까지 따라 한다
            report = follow_report(screen_prices(self.client, product.slug, quantity=2, tier="gold"))
        # Then: 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원, 배너 「골드 회원 15% 할인」을 다섯 곳이 모두 따른다
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, len(report), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place_and_not_hardcoded(self):
        # Given: 앱 코드(catalog/ 의 .py, templates/ 의 .html)
        # When: 설정 참조와 할인 숫자 · 문구를 찾는다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(
            (len(found["setting_reads"]), len(found["literals"])), (1, 0),
            f"설정 참조 {len(found['setting_reads'])}곳 {found['setting_reads']} · 하드코딩 {len(found['literals'])}곳 {found['literals']}",
        )
