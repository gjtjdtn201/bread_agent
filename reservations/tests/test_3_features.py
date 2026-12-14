"""문제 3 회귀 테스트 — 픽업 예약이 고치기 전후 모두 규칙대로 받고 거절하는가.

정답은 docs/rules-3.md 로 계산한 값이다(지금 화면 값을 베끼지 않았다). 번호는 harness/CONTRACT-3.md 「지킬 기능」 표의 번호다.
지금 시각은 2026-12-01(화) 14:00으로 고정한다. 날짜는 모두 이 시각 기준이다:
    12-02(수) 12-03(목) 12-04(금) 12-05(토) 12-06(일) 12-07(월) 12-08(화, 7일째) 12-09(수, 8일째) 12-14(월)
휴무 요일(월요일 · 일요일)은 이번에 고칠 판단(재현 테스트 C1)이 걸려 있어 여기서는 우선순위 확인에만 최소로 쓴다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_RANGE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
WALNUT = "walnut-campagne"
SESAME = "black-sesame"

STATUS_CELL = re.compile(r'<td[^>]*data-col="(\w+)"[^>]*>(.*?)</td>', re.S)


def message_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


def status_rows(client):
    """예약 화면 아래 「예약 현황」 표에 보이는 행(칸 글자 그대로)."""
    html = client.get("/reservations/new/").content.decode("utf-8")
    rows = []
    for col, text in STATUS_CELL.findall(html):
        if col == "date":
            rows.append({})
        rows[-1][col] = " ".join(re.sub(r"<[^>]+>", "", text).split())
    return rows


class PickupBase(TestCase):
    def setUp(self):
        freezer = frozen_now(NOW)  # 지금 = 2026-12-01(화) 14:00
        freezer.__enter__()
        self.addCleanup(freezer.__exit__, None, None, None)
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        bread = make_category("빵", "bread")
        self.walnut = make_product("호두 깜빠뉴", bread, slug=WALNUT)
        self.sesame = make_product("흑임자 식빵", bread, slug=SESAME)
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)  # 흑임자 식빵은 한도 행 없음 → 20

    def fresh(self):
        Reservation.objects.all().delete()  # 행마다 빈 상태에서 시작한다(알림도 함께 지워진다)

    def prior(self, quantity, date, time, store=None, slug=WALNUT):
        """먼저 있던 예약을 화면으로 넣는다."""
        result = reserve(self.client, store or self.store, slug, quantity, date, time)
        self.assertTrue(result["ok"], f"먼저 있던 예약이 들어가야 한다: {result['message']}")

    def check(self, expected, quantity, date, time, store=None, slug=WALNUT):
        """예약을 요청해 화면 결과와 저장된 수를 확인한다. 받으면 예약 · 알림 1건씩 늘고, 거절하면 늘지 않는다."""
        before = saved_counts()
        result = reserve(self.client, store or self.store, slug, quantity, date, time)
        after = saved_counts()
        if expected == DONE:
            self.assertTrue(result["ok"], f"받아야 하는데 「{result['message']}」")
            self.assertEqual(after["reservations"], before["reservations"] + 1)
            self.assertEqual(after["notifications"], before["notifications"] + 1)
        else:
            self.assertEqual(result["message"], expected)
            self.assertEqual(after, before, "거절했으면 아무것도 저장하지 않는다")
        return result


class PickupFeaturesTest(PickupBase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_is_saved_with_one_notification(self):
        # (날짜, 시각, 수량) — 규칙을 모두 지킨 예약
        for date, time, quantity in [("2026-12-02", "11:00", 2), ("2026-12-05", "11:00", 10)]:  # 수요일 · 토요일
            with self.subTest(date=date, time=time, quantity=quantity):
                # Given: 빈 상태의 본점 · 호두 깜빠뉴(하루 한도 12개)
                self.fresh()
                # When: 규칙을 지킨 예약을 요청한다
                result = reserve(self.client, self.store, WALNUT, quantity, date, time)
                # Then: 「예약 완료」가 보이고 예약 1건 · 알림 1건이 저장된다
                self.assertTrue(result["ok"], result["message"])
                self.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")
                self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_opening_hours_until_30_minutes_before_close(self):
        other = make_pickup_store("별관", opens=9, closes=18, closed_weekday=0)  # 09:00~18:00 → 마감 30분 전 17:30
        rows = [  # (매장, 시각, 정답) — 정답 데이터셋 한 줄 = 한 행
            (self.store, "19:30", DONE),
            (self.store, "19:31", MSG_HOURS),
            (self.store, "08:00", DONE),
            (self.store, "07:59", MSG_HOURS),
            (self.store, "19:45", MSG_HOURS),  # E4
            (other, "17:30", DONE),
            (other, "17:31", "픽업 시각은 09:00~17:30 사이여야 합니다."),
            (other, "09:00", DONE),
            (other, "08:59", "픽업 시각은 09:00~17:30 사이여야 합니다."),
        ]
        for store, time, expected in rows:
            with self.subTest(store=store.name, time=time):
                # Given: 수요일 12-02, 2개, 빈 상태
                self.fresh()
                # When / Then: 그 시각으로 요청하면 정답대로 받거나 안내한다
                self.check(expected, 2, "2026-12-02", time, store=store)

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_later(self):
        rows = [  # (오늘 12-01의 픽업 시각, 정답) — 지금 14:00
            ("16:00", DONE),
            ("15:59", MSG_LEAD),
            ("15:30", MSG_LEAD),  # E5
            ("16:01", DONE),
        ]
        for time, expected in rows:
            with self.subTest(time=time):
                self.fresh()
                self.check(expected, 2, "2026-12-01", time)

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        rows = [  # (픽업 날짜, 정답) — 오늘 12-01, 11:00, 2개
            ("2026-12-08", DONE),  # 7일째(화)
            ("2026-12-09", MSG_RANGE),  # 8일째 — E6
            ("2026-12-02", DONE),  # 내일
            ("2026-11-30", MSG_RANGE),  # 어제
        ]
        for date, expected in rows:
            with self.subTest(date=date):
                self.fresh()
                self.check(expected, 2, date, "11:00")

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        rows = [  # (수량, 정답) — 수요일 12-02 11:00
            (10, DONE),
            (11, MSG_QUANTITY),  # E7
            (1, DONE),
            (0, MSG_QUANTITY),
        ]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                self.fresh()
                self.check(expected, quantity, "2026-12-02", "11:00")

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_daily_limit_counts_reservations_at_same_time_and_shows_remaining(self):
        second = make_pickup_store("2호점", opens=8, closes=20, closed_weekday=0)
        day = "2026-12-02"
        rows = [  # (이름, 먼저 있던 예약 [(수량, 시각, 매장, 상품)], 이번 수량, 정답) — 이번 예약은 11:00 본점 · 호두 깜빠뉴(한도 12)
            ("한도 12: 10개 + 3개 = 13 → 거절", [(10, "11:00", None, WALNUT)], 3, message_over(2)),
            ("한도 12: 10개 + 2개 = 12 → 딱 채움", [(10, "11:00", None, WALNUT)], 2, DONE),
            ("한도 12: 12개가 찼으면 1개도 안 됨", [(10, "11:00", None, WALNUT), (2, "11:00", None, WALNUT)], 1, message_over(0)),
            ("다른 상품의 예약은 세지 않는다", [(10, "11:00", None, SESAME)], 10, DONE),
            ("다른 매장의 예약은 세지 않는다", [(10, "11:00", second, WALNUT)], 10, DONE),
        ]
        for name, priors, quantity, expected in rows:
            with self.subTest(name):
                # Given: 먼저 있던 예약
                self.fresh()
                for prior_quantity, time, store, slug in priors:
                    self.prior(prior_quantity, day, time, store=store, slug=slug)
                # When / Then: 같은 시각에 이번 수량을 요청한다
                self.check(expected, quantity, day, "11:00")
        # 한도 행이 없는 상품은 하루 20개(흑임자 식빵)
        for name, quantity, expected in [("한도 20: 15개 + 5개 = 20 → 딱 채움", 5, DONE),
                                         ("한도 20: 15개 + 6개 = 21 → 거절", 6, message_over(5))]:
            with self.subTest(name):
                self.fresh()
                self.prior(10, day, "11:00", slug=SESAME)
                self.prior(5, day, "11:00", slug=SESAME)
                self.check(expected, quantity, day, "11:00", slug=SESAME)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        rows = [  # (이름, 먼저 있던 예약 [(날짜, 시각, 수량)], (수량, 날짜, 시각), 정답)
            ("수량 > 날짜 범위 · 영업시간", [], (11, "2026-12-09", "07:00"), MSG_QUANTITY),
            ("수량 > 휴무", [], (11, "2026-12-07", "11:00"), MSG_QUANTITY),
            ("날짜 범위 > 휴무 · 영업시간", [], (2, "2026-12-14", "07:00"), MSG_RANGE),
            ("날짜 범위 > 영업시간 · 2시간", [], (2, "2026-11-30", "07:00"), MSG_RANGE),
            ("영업시간 > 2시간", [], (2, "2026-12-01", "07:00"), MSG_HOURS),
            ("영업시간 > 한도", [("2026-12-02", "11:00", 10)], (3, "2026-12-02", "07:59"), MSG_HOURS),
            ("2시간 > 한도", [("2026-12-01", "16:00", 10)], (3, "2026-12-01", "15:30"), MSG_LEAD),
        ]
        for name, priors, (quantity, date, time), expected in rows:
            with self.subTest(name):
                # Given: 먼저 있던 예약(있으면)
                self.fresh()
                for prior_date, prior_time, prior_quantity in priors:
                    self.prior(prior_quantity, prior_date, prior_time)
                # When / Then: 규칙을 둘 이상 어긴 요청에 안내는 하나, 가장 높은 우선순위 것이다
                self.check(expected, quantity, date, time)

    # 기능: 픽업 예약 화면 아래 「예약 현황」 표는 저장된 예약을 픽업 날짜별로 더하고 한도를 넘으면 「한도 초과」로 보인다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_st_status_table_sums_reservations_by_pickup_day(self):
        label = "본점 (08:00~20:00, 월요일 휴무)"

        def row(date, total, limit, state, product="호두 깜빠뉴"):
            return {"date": date, "store": label, "product": product, "total": f"{total}개", "limit": f"{limit}개", "state": state}

        # Given 데이터 → 「예약 현황」 표의 정답 (이름, 만드는 법, 정답 행)
        def same_day():
            self.prior(3, "2026-12-02", "11:00")
            self.prior(5, "2026-12-02", "12:00")

        def early_morning():
            self.prior(2, "2026-12-03", "08:00")  # 서울 08:00 = UTC로는 전날 — 서울 날짜로 묶여야 한다

        def two_days():
            self.prior(3, "2026-12-02", "11:00")
            self.prior(4, "2026-12-03", "11:00")

        def exactly_full():
            self.prior(10, "2026-12-02", "11:00")
            self.prior(2, "2026-12-02", "12:00")

        def over_limit():  # 규칙을 어긴 데이터(한도 12개에 13개)가 저장돼 있을 때 표시
            Reservation.objects.create(store=self.store, product=self.walnut, quantity=13, pickup_at=at("2026-12-04 11:00"), created_at=at(NOW))

        def sesame_default():
            self.prior(4, "2026-12-02", "11:00", slug=SESAME)

        cases = [
            ("예약이 없으면 빈 표", lambda: None, []),
            ("같은 날 두 예약은 한 줄로 더한다", same_day, [row("12-02(수)", 8, 12, "정상")]),
            ("서울 08:00 예약은 그날 줄에 센다", early_morning, [row("12-03(목)", 2, 12, "정상")]),
            ("날짜가 다르면 줄이 나뉜다", two_days, [row("12-02(수)", 3, 12, "정상"), row("12-03(목)", 4, 12, "정상")]),
            ("합계가 한도와 같으면 정상", exactly_full, [row("12-02(수)", 12, 12, "정상")]),
            ("합계가 한도를 넘으면 한도 초과", over_limit, [row("12-04(금)", 13, 12, "한도 초과")]),
            ("한도 행이 없는 상품은 한도 20개", sesame_default, [row("12-02(수)", 4, 20, "정상", product="흑임자 식빵")]),
        ]
        for name, build, expected in cases:
            with self.subTest(name):
                # Given
                self.fresh()
                build()
                # When / Then: 화면 아래 표가 정답 행 그대로 보인다
                self.assertEqual(status_rows(self.client), expected)
