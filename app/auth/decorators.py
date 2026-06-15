"""
app/auth/decorators.py — RBAC decorators for FoodTrace.

@admin_required  — permits only users with the 'system_admin' role.
@roles_required  — permits users whose role is in the supplied list.
"""

from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt


def admin_required(fn):
    """
    Decorator that restricts a route to System Admin users only.

    Returns HTTP 403 for any authenticated user whose role is not
    'system_admin'. Satisfies Requirements 2.2 and 2.7.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        if claims.get("role") != "system_admin":
            return jsonify(
                error="forbidden",
                message="Administrator access required.",
                status=403,
            ), 403
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*allowed_roles: str):
    """
    Decorator factory that restricts a route to users with one of the
    specified roles.

    Usage::

        @roles_required("system_admin", "farm_manager")
        def my_route():
            ...
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            if claims.get("role") not in allowed_roles:
                return jsonify(
                    error="forbidden",
                    message=f"Access restricted to roles: {', '.join(allowed_roles)}.",
                    status=403,
                ), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator
