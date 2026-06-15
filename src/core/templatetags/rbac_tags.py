from django import template
from core.rbac import has_perm as _has_perm

register = template.Library()


@register.simple_tag
def has_perm(user, perm: str) -> bool:
    """Return True if *user* holds RBAC permission *perm*.

    Usage in templates::

        {% load rbac_tags %}
        {% has_perm request.user "students.add" as can_add %}
        {% if can_add %}<a href="...">Add student</a>{% endif %}
    """
    return _has_perm(user, perm)
