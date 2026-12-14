from django.test import SimpleTestCase

from catalog.tests import ids


def _report(issues):
    return "\n".join(issues)


class ReservationsIdsTest(SimpleTestCase):
    """notes/FEATURE_MAP.md의 ID와 reservations/tests의 테스트 주석을 맞춰 본다."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rows = ids.read_map()

    # 기능 · 테스트 ID가 F-{DOMAIN}-{NNN} · T-{DOMAIN}-{NNN}-{TYPE}-{NNN} 형식이다
    def test_ids_have_valid_format(self):
        self.assertEqual([], ids.check_format(self.rows), _report(ids.check_format(self.rows)))

    # 기능 · 테스트 ID가 저장소 안에서 하나씩이다
    def test_ids_are_unique(self):
        self.assertEqual([], ids.check_duplicates(self.rows), _report(ids.check_duplicates(self.rows)))

    # 매핑과 reservations/tests의 테스트 주석이 어긋나지 않는다
    def test_map_matches_test_comments(self):
        issues = ids.check_map_vs_comments(self.rows, ids.ROOT / "reservations" / "tests")
        self.assertEqual([], issues, _report(issues))
