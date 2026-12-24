"""Facade re-exporting split R23 role builders."""
from .roles_extender import extender_roles
from .roles_result import finalize_result, overall_status
from .roles_starter import starter_roles
from .roles_static import static_roles

__all__ = ["starter_roles", "extender_roles", "static_roles",
           "overall_status", "finalize_result"]
