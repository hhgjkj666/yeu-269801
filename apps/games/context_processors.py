from pathlib import Path

from django.conf import settings


def _asset_version(relative: str) -> int:
    """用文件的修改时间当版本号，样式/脚本一改，浏览器就会拿新的。

    不加这个的话，改完 CSS 后浏览器会一直用缓存，页面看起来"没生效"。
    """
    path = Path(settings.BASE_DIR) / "static" / relative
    try:
        return int(path.stat().st_mtime)
    except OSError:
        return 0


def site(request):
    """把站点名称等信息注入所有模板。"""
    return {
        "SITE_NAME": settings.SITE_NAME,
        "SITE_TAGLINE": settings.SITE_TAGLINE,
        "SITE_DESCRIPTION": settings.SITE_DESCRIPTION,
        "SITE_FOOTER_NOTE": settings.SITE_FOOTER_NOTE,
        "current_path": request.path,
        "CSS_VERSION": _asset_version("css/style.css"),
        "JS_VERSION": _asset_version("js/app.js"),
    }
