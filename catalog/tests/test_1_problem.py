"""문제 1 재현 테스트 — 상품이 늘어도 목록을 여는 쿼리 수가 늘지 않아야 한다(고치기 전에는 실패가 정상)."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8


def count_queries(client):
    with CaptureQueriesContext(connection) as captured:
        response = client.get("/products/")
    assert response.status_code == 200
    return len(captured.captured_queries), response.content.count(b"data-product=")


class ProductListQueryCountTest(TestCase):
    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        few_queries, few_rows = count_queries(self.client)
        make_products(20, category, stores)
        many_queries, many_rows = count_queries(self.client)
        self.assertEqual((few_rows, many_rows), (5, 25))
        self.assertEqual(
            many_queries, few_queries,
            f"상품 {few_rows}개 → 쿼리 {few_queries}개, 상품 {many_rows}개 → 쿼리 {many_queries}개({many_queries - few_queries}개 증가)",
        )
        self.assertLessEqual(many_queries, MAX_QUERIES, f"상품 {many_rows}개 → 쿼리 {many_queries}개(기준 {MAX_QUERIES}개 이하)")
