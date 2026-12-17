from django.conf import settings

from .build_info import get_build_info
from .models import Commission
from .permissions import is_commission_member, is_staff_member


def coadesk(request):
    user = getattr(request, "user", None)
    return {
        "commission": Commission.load(),
        "build": get_build_info(),
        "is_staff_member": bool(user and is_staff_member(user)),
        "is_commission_member": bool(user and is_commission_member(user)),
        "map_tile_url": settings.COADESK_MAP_TILE_URL,
        "map_attribution": settings.COADESK_MAP_ATTRIBUTION,
        "llm_enabled": bool(settings.COADESK_LLM_URL),
    }
