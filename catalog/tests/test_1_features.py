"""문제 1 회귀 테스트 — 상품 목록이 고치기 전후 모두 규칙대로 보이는가.

정답은 docs/rules-1.md 로 계산한 값이다(지금 화면 값을 베끼지 않았다). 번호는 harness/CONTRACT-1.md 「지킬 기능」 표의 번호다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

ROW_COUNT = re.compile(r'id="row-count">\s*(\d+)개')
DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


def detail_rating(client, product):
    html = client.get(f"/products/{product.slug}/").content.decode("utf-8")
    return " ".join(DETAIL_RATING.search(html).group(1).split())


class ProductListFeaturesTest(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        cake = make_category("케이크", "cake")
        active = [make_product(f"판매 {i}", cake) for i in range(5)]
        make_product("중지 상품", cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(sorted(names(rows)), sorted(p.name for p in active),
                         f"판매 중 5개 + 판매 중지 1개 → 5줄이어야 하는데 {len(rows)}줄: {names(rows)}")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_order_by_category_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)  # 먼저 등록하지만 순서는 2
        make_product("우유 식빵", bread)
        make_product("곡물 식빵", bread)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(list_rows(self.client)), ["녹차 롤", "호두 롤", "곡물 식빵", "우유 식빵"])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_and_limited_to_three(self):
        cake = make_category("케이크", "cake")
        make_product("재료3", cake, ingredients=["호두", "밀가루", "버터"])
        make_product("재료4", cake, ingredients=["호두", "밀가루", "설탕", "버터"])
        make_product("재료5", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재료3"]["ingredients"], "밀가루, 버터, 호두", "재료 3개 → 3개 모두, 「외 0개」 없음")
        self.assertEqual(rows["재료4"]["ingredients"], "밀가루, 버터, 설탕 외 1개", "재료 4개 → 3개 + 「외 1개」")
        self.assertEqual(rows["재료5"]["ingredients"], "달걀, 밀가루, 버터 외 2개", "재료 5개 → 3개 + 「외 2개」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_counts_open_stores_only(self):
        cake = make_category("케이크", "cake")
        main, gangnam, closed = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        make_product("섞임", cake, stocks=[(main, 3), (gangnam, 4), (closed, 10)], reviews=[4, 5, (1, True)])
        make_product("휴업만", cake, stocks=[(closed, 5)])
        make_product("영업 0", cake, stocks=[(main, 0)])
        make_product("영업 1", cake, stocks=[(main, 1)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["섞임"]["stock"], "7개", "영업 3 + 4 + 휴업 10 → 7개(리뷰 3개가 합을 부풀리면 안 된다)")
        self.assertEqual(rows["휴업만"]["stock"], "품절", "휴업 매장에만 5개 → 품절")
        self.assertEqual(rows["영업 0"]["stock"], "품절", "영업 매장 0개 → 품절")
        self.assertEqual(rows["영업 1"]["stock"], "1개", "영업 매장 1개 → 1개")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_excludes_hidden_reviews(self):
        cake = make_category("케이크", "cake")
        make_product("평균", cake, reviews=[4, 4, 5, 4, (1, True)])
        make_product("없음", cake)
        make_product("하나", cake, reviews=[5])
        make_product("숨김만", cake, reviews=[(3, True)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["평균"]["rating"], "4.3 (4)", "4 · 4 · 5 · 4 = 17 ÷ 4 = 4.25 → 4.3, 숨김 1점은 뺀다")
        self.assertEqual(rows["없음"]["rating"], "리뷰 없음")
        self.assertEqual(rows["하나"]["rating"], "5.0 (1)")
        self.assertEqual(rows["숨김만"]["rating"], "리뷰 없음", "보이는 리뷰가 없으면 리뷰 없음")

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r5_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake")
        cases = {
            "평균": (make_product("평균", cake, reviews=[4, 4, 5, 4, (1, True)]), "4.3 (4)"),
            "없음": (make_product("없음", cake), "리뷰 없음"),
            "하나": (make_product("하나", cake, reviews=[5]), "5.0 (1)"),
        }
        rows = by_name(list_rows(self.client))
        for name, (product, expected) in cases.items():
            with self.subTest(product=name):
                self.assertEqual(detail_rating(self.client, product), expected, f"상세 별점({name})")
                self.assertEqual(rows[name]["rating"], expected, f"목록 별점({name})")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake")
        make_product("호두 롤", cake, slug="cake-001")
        row = list_rows(self.client)[0]
        self.assertEqual(row["href"], "/products/cake-001/")
        response = self.client.get(row["href"])
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "호두 롤")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        stock = make_product("재고", cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(by_name(list_rows(self.client))["재고"]["stock"], "7개")
        Stock.objects.filter(store=main, product=stock).update(quantity=8)
        self.assertEqual(by_name(list_rows(self.client))["재고"]["stock"], "12개", "본점 3 → 8로 바꾼 뒤 8 + 4 = 12개")

        reviewed = make_product("리뷰", cake, reviews=[4, 4])
        self.assertEqual(by_name(list_rows(self.client))["리뷰"]["rating"], "4.0 (2)")
        Review.objects.create(product=reviewed, rating=5)
        self.assertEqual(by_name(list_rows(self.client))["리뷰"]["rating"], "4.3 (3)", "5점 추가 → 13 ÷ 3 = 4.3")
        Review.objects.filter(pk=Review.objects.filter(product=reviewed, rating=4).first().pk).update(is_hidden=True)
        self.assertEqual(by_name(list_rows(self.client))["리뷰"]["rating"], "4.5 (2)", "4점 하나 숨김 → 9 ÷ 2 = 4.5")

    # 상품 목록의 종류 칸에 그 상품의 종류 이름이 보인다
    def test_r8_category_column(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("케이크 상품", cake)
        make_product("식빵 상품", bread)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["케이크 상품"]["category"], "케이크")
        self.assertEqual(rows["식빵 상품"]["category"], "식빵")

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_r9_category_filter(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("케이크 가", cake)
        make_product("케이크 나", cake)
        make_product("식빵 가", bread)
        make_product("식빵 나", bread)
        make_product("중지 케이크", cake, is_active=False)
        self.assertEqual(names(list_rows(self.client, "/products/?category=cake")), ["케이크 가", "케이크 나"])
        self.assertEqual(names(list_rows(self.client, "/products/?category=bread")), ["식빵 가", "식빵 나"])
        self.assertEqual(self.client.get("/products/?category=none").status_code, 404, "없는 종류 → 404")

    # 상품 목록 제목 옆에 보이는 상품 수가 보이는 줄 수와 같다
    def test_r10_row_count_matches_rows(self):
        def shown(url="/products/"):
            html = self.client.get(url).content.decode("utf-8")
            return ROW_COUNT.search(html).group(1), len(read_rows(html))

        self.assertEqual(shown(), ("0", 0), "판매 중 0개 → 「0개」, 0줄")
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        for i in range(2):
            make_product(f"케이크 {i}", cake)
        for i in range(3):
            make_product(f"식빵 {i}", bread)
        make_product("중지", bread, is_active=False)
        self.assertEqual(shown(), ("5", 5), "판매 중 5개 + 판매 중지 1개 → 「5개」, 5줄")
        self.assertEqual(shown("/products/?category=cake"), ("2", 2), "케이크 선택 → 「2개」, 2줄")
