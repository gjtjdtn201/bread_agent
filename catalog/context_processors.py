"""모든 화면에 회원 등급과 할인율을 넘긴다(머리글의 등급 선택과 배너, 상품 목록의 회원가 칸에서 쓴다)."""

from .templatetags.member import member_rate

TIER_LABELS = {"basic": "일반", "gold": "골드"}


def member(request):
    tier = request.session.get("member_tier", "basic")
    return {
        "member_tier": tier,
        "member_tier_label": TIER_LABELS.get(tier, "일반"),
        "member_rate": member_rate(tier),
        "show_member_price": tier != "basic",
        "cart_count": sum(request.session.get("cart", {}).values()),
    }
