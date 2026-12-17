"""Who may do what.

* Staff (``is_staff`` users or members of the "Commission staff" group) run
  the review: triage, reports, decisions, meetings and inspections.
* Commissioners (the "Commissioners" group) can read everything staff can,
  so they can prepare for meetings, but cannot change records.
* Everyone else, including applicants, uses the public pages.
"""

from __future__ import annotations

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

STAFF_GROUP = "Commission staff"
COMMISSIONER_GROUP = "Commissioners"


def _in_group(user, name: str) -> bool:
    if not user.is_authenticated:
        return False
    cache = getattr(user, "_coadesk_groups", None)
    if cache is None:
        cache = set(user.groups.values_list("name", flat=True))
        user._coadesk_groups = cache
    return name in cache


def is_staff_member(user) -> bool:
    return bool(
        user.is_authenticated and (user.is_staff or user.is_superuser or _in_group(user, STAFF_GROUP))
    )


def is_commission_member(user) -> bool:
    return is_staff_member(user) or _in_group(user, COMMISSIONER_GROUP)


def _require(check):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not check(request.user):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


commission_required = _require(is_commission_member)
staff_required = _require(is_staff_member)
