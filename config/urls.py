"""项目总路由。"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as static_serve

admin.site.site_header = f"{settings.SITE_NAME} · 管理后台"
admin.site.site_title = f"{settings.SITE_NAME} 后台"
admin.site.index_title = "内容管理"


def serve_media(request, path):
    """提供 media 文件，但修正 .tar.gz 的响应头。

    原因：Django 的 FileResponse 会用 mimetypes 猜出 (类型, 编码)，
    对 .tar.gz 得到 ("application/x-tar", "gzip")，于是自动加上
    Content-Encoding: gzip —— 浏览器会**透明解压**再交给 JS。
    而网页版游戏的引导代码拿到的是裸 tar，按 gzip 解析直接抛
    「not a gzip file」，画面就永远停在 Loading。

    这里把 .tar.gz/.tgz 明确标成 application/gzip 且不带编码头，
    让 Python 端拿到真正的 gzip 字节。
    """
    response = static_serve(request, path, document_root=settings.MEDIA_ROOT)
    if path.endswith((".tar.gz", ".tgz")):
        response.headers["Content-Type"] = "application/gzip"
        response.headers.pop("Content-Encoding", None)
    return response


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.games.urls", namespace="games")),
    # media 在所有模式下都由 Django 提供：内网部署（waitress）没有反向代理，
    # 关掉 DEBUG 后如果这里不注册，封面、exe、网页版游戏全部 404。
    # 外网部署建议在 nginx 里直接 alias 掉这个前缀，别让 Django 扛大文件。
    re_path(rf"^{settings.MEDIA_URL.lstrip('/')}(?P<path>.*)$", serve_media),
]

# 自定义错误页（DEBUG=0 时生效）
handler404 = "apps.games.views.page_not_found"
handler500 = "apps.games.views.server_error"
