"""模板里用得到的小工具。"""

from __future__ import annotations

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def querystring(context, **kwargs) -> str:
    """在保留当前 GET 参数的基础上替换若干项，用于排序/分页链接。

    例：{% querystring page=2 %} / {% querystring sort="new" page=None %}
    """
    request = context.get("request")
    if request is None:
        return ""
    params = request.GET.copy()
    for key, value in kwargs.items():
        if value is None or value == "":
            params.pop(key, None)
        else:
            params[key] = value
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else ""


@register.filter
def compact_number(value) -> str:
    """把 12000 显示成 1.2万，让卡片上的数字不至于太长。"""
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        return str(value)
    if number >= 100_000_000:
        return f"{number / 100_000_000:.1f}亿"
    if number >= 10_000:
        return f"{number / 10_000:.1f}万".replace(".0万", "万")
    return str(number)
