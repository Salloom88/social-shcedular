"""Platform-admin (super admin) access control.

There is no "platform admin" role distinct from Django's built-in
is_superuser anywhere else in this codebase (apps.credentials.admin gates
Django-admin CRUD on it the same way) — this decorator is the first use of
it for a custom (non-Django-admin) view, backing the /platform/billing/
control panel.
"""

import functools

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def require_superuser(view_func):
    @functools.wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied("Platform admin access required.")
        return view_func(request, *args, **kwargs)

    return login_required(_wrapped)
