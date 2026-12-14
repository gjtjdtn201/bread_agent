"""문제 3 재현 테스트 — 알려진 버그 둘(휴무 요일 · 하루 한도 합산). 고치기 전에는 실패가 정상, 고친 뒤 통과해야 한다.

정답은 docs/rules-3.md 로 계산한 값이다. 지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 정답으로 옮기지 않았다.
번호(C1 · C2)는 harness/CONTRACT-3.md 「재현 테스트」 표의 번호다. 지금 시각은 2026-12-01(화) 14:00으로 고정한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_CLOSED_MONDAY = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
WALNUT = "walnut-campagne"
SESAME = "black-sesame"


def message_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupProblemBase(TestCase):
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


class ClosedWeekdayProblemTest(PickupProblemBase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_monday_rejected_and_sunday_accepted(self):
        rows = [  # (픽업 날짜, 정답) — 본점(월요일 휴무), 11:00, 2개
            ("2026-12-07", MSG_CLOSED_MONDAY),  # 월요일 — E2
            ("2026-12-06", DONE),  # 일요일 — E3
        ]
        for date, expected in rows:
            with self.subTest(date=date):
                # Given: 저장된 예약이 없다
                self.fresh()
                # When: 그 날짜로 요청한다
                self.check(expected, 2, date, "11:00")
                # Then: 거절이면 저장 0건, 받으면 예약 1건 · 알림 1건
                self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0} if expected != DONE
                                 else {"reservations": 1, "notifications": 1})

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_closed_weekday_follows_store_setting(self):
        sunday_closed = make_pickup_store("일요점", opens=8, closes=20, closed_weekday=6)  # 일요일 휴무
        tuesday_closed = make_pickup_store("화요점", opens=8, closes=20, closed_weekday=1)  # 화요일 휴무
        rows = [  # (매장, 픽업 날짜, 정답) — 11:00, 2개
            (sunday_closed, "2026-12-06", "선택한 날(일요일)은 일요점 휴무일입니다."),
            (sunday_closed, "2026-12-07", DONE),
            (tuesday_closed, "2026-12-08", "선택한 날(화요일)은 화요점 휴무일입니다."),
            (tuesday_closed, "2026-12-07", DONE),
            (tuesday_closed, "2026-12-02", DONE),  # 수요일(7일 이내)
            (self.store, "2026-12-08", DONE),  # 본점: 화~토는 받는다
            (self.store, "2026-12-02", DONE),
            (self.store, "2026-12-03", DONE),
            (self.store, "2026-12-04", DONE),
            (self.store, "2026-12-05", DONE),
        ]
        for store, date, expected in rows:
            with self.subTest(store=store.name, date=date):
                self.fresh()
                self.check(expected, 2, date, "11:00", store=store)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-003
    def test_c1_closed_day_message_beats_opening_hours_message(self):
        # Given: 월요일(휴무) 12-07, 영업시간도 어기는 19:45
        self.fresh()
        # When / Then: 우선순위가 높은 휴무 안내 하나만 보이고 저장 0건
        self.check(MSG_CLOSED_MONDAY, 2, "2026-12-07", "19:45")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})


class DailyLimitProblemTest(PickupProblemBase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_same_day_at_other_times(self):
        rows = [  # (이름, 먼저 있던 예약 [(날짜, 시각, 수량)], 이번 (수량, 날짜, 시각), 정답) — 본점 · 호두 깜빠뉴, 하루 한도 12
            ("10개 + 3개 = 13 → 남은 수량 2개로 거절 (E8)", [("2026-12-02", "11:00", 10)], (3, "2026-12-02", "12:00"), message_over(2)),
            ("10개 + 2개 = 12 → 한도를 딱 채워 받는다 (E9)", [("2026-12-02", "11:00", 10)], (2, "2026-12-02", "12:00"), DONE),
            ("다른 날의 예약은 세지 않는다", [("2026-12-03", "11:00", 10)], (10, "2026-12-02", "12:00"), DONE),
            ("나중 시각의 예약도 센다", [("2026-12-02", "12:00", 10)], (3, "2026-12-02", "11:00"), message_over(2)),
            ("서울 08:00 예약도 그날 합계에 센다", [("2026-12-02", "08:00", 10)], (3, "2026-12-02", "19:30"), message_over(2)),
            ("시각이 서로 다른 예약 셋을 더한다", [("2026-12-02", "11:00", 10), ("2026-12-02", "15:00", 1)], (2, "2026-12-02", "19:00"), message_over(1)),
            ("한도가 찼으면 남은 수량 0개", [("2026-12-02", "11:00", 10), ("2026-12-02", "15:00", 2)], (1, "2026-12-02", "12:00"), message_over(0)),
        ]
        for name, priors, (quantity, date, time), expected in rows:
            with self.subTest(name):
                # Given: 먼저 있던 예약
                self.fresh()
                for prior_date, prior_time, prior_quantity in priors:
                    self.prior(prior_quantity, prior_date, prior_time)
                # When / Then: 다른 시각으로 요청하면 그날 합계로 판단하고, 거절이면 저장하지 않는다
                self.check(expected, quantity, date, time)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-002
    def test_c2_default_limit_also_counts_same_day(self):
        rows = [  # (이번 수량, 정답) — 한도 행이 없는 흑임자 식빵(하루 20), 11:00에 10개 · 12:00에 5개가 이미 있다
            (5, DONE),  # 15 + 5 = 20
            (6, message_over(5)),  # 15 + 6 = 21
        ]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                self.fresh()
                self.prior(10, "2026-12-02", "11:00", slug=SESAME)
                self.prior(5, "2026-12-02", "12:00", slug=SESAME)
                self.check(expected, quantity, "2026-12-02", "15:00", slug=SESAME)
