"""상품 목록 표의 회원가 칸에 쓰는 템플릿 필터.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
"""

from django import template
from django.conf import settings

register = template.Library()


def member_rate(tier):
    """회원 등급의 할인율(%). 할인율을 설정에서 읽는 유일한 곳이다. 모르는 등급은 할인이 없다."""
    return settings.MEMBER_DISCOUNT_RATES.get(tier, 0)


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다. 모든 화면이 이 계산을 쓴다."""
    discounted = price * (100 - member_rate(tier)) // 100
    return discounted - discounted % 10  # 10원 미만 버림


def price_for(price, tier):
    """등급에 맞게 실제로 받는 단가. 할인이 없는 등급은 정가 그대로다."""
    return member_price(price, tier) if member_rate(tier) else price
