"""GameHub 项目配置。

所有部署相关的开关都走环境变量，方便老师在不同服务器上直接复用同一份代码：
    DJANGO_SECRET_KEY   生产环境必须设置
    DJANGO_DEBUG        生产环境设为 0
    DJANGO_ALLOWED_HOSTS 逗号分隔，例如 "game.example.com,127.0.0.1"
    DJANGO_TIME_ZONE    默认 Asia/Shanghai
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: list[str] | None = None) -> list[str]:
    raw = os.environ.get(name, "")
    values = [item.strip() for item in raw.split(",") if item.strip()]
    return values or list(default or [])


def database_from_url(url: str) -> dict:
    """把 DATABASE_URL 解析成 Django 的 DATABASES 配置。

    Vercel 这类 serverless 平台没有可写的磁盘，SQLite 放上去只能读不能写，
    点赞、计数、后台全部失效，所以线上必须挂一个外部数据库。
    Neon / Supabase / Railway 之类都会给一条 postgres://... 的连接串，
    这里直接解析，省掉 dj-database-url 这个依赖。
    """
    from urllib.parse import parse_qs, unquote, urlparse

    parsed = urlparse(url)
    scheme = parsed.scheme.split("+")[0]
    engines = {
        "postgres": "django.db.backends.postgresql",
        "postgresql": "django.db.backends.postgresql",
        "mysql": "django.db.backends.mysql",
    }
    engine = engines.get(scheme)
    if engine is None:
        raise ValueError(f"不支持的 DATABASE_URL 协议：{scheme}")

    options: dict[str, str] = {}
    query = parse_qs(parsed.query)
    # Neon / Supabase 强制 SSL，把参数透传过去
    for key in ("sslmode", "connect_timeout", "application_name"):
        if key in query:
            options[key] = query[key][0]

    config = {
        "ENGINE": engine,
        "NAME": parsed.path.lstrip("/"),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or ""),
        # serverless 每次调用可能是新实例，长连接只会把数据库连接数撑爆
        "CONN_MAX_AGE": 0,
        "CONN_HEALTH_CHECKS": True,
    }
    if options:
        config["OPTIONS"] = options
    return config


# --------------------------------------------------------------------------
# 基础
# --------------------------------------------------------------------------
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-key-change-me-before-deploying-gamehub",
)
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    ["*"] if DEBUG else ["127.0.0.1", "localhost", ".vercel.app"],
)

# Vercel 部署后站点挂在 https://<project>.vercel.app，CSRF 校验要认得它
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    ["https://*.vercel.app"] if not DEBUG else [],
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.games",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": False,  # 下面显式给了 loaders，Django 不允许同时开 APP_DIRS
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.games.context_processors.site",
            ],
            # Django 新版默认给模板上了缓存加载器，改完 .html 还得重启才生效，
            # 调试时太别扭；开发环境显式关掉，生产环境才走缓存。
            "loaders": (
                [
                    "django.template.loaders.filesystem.Loader",
                    "django.template.loaders.app_directories.Loader",
                ]
                if DEBUG
                else [
                    (
                        "django.template.loaders.cached.Loader",
                        [
                            "django.template.loaders.filesystem.Loader",
                            "django.template.loaders.app_directories.Loader",
                        ],
                    )
                ]
            ),
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --------------------------------------------------------------------------
# 数据库
#   本地 / 内网：默认 SQLite（db.sqlite3），够一个班级规模用
#   Vercel 等 serverless：必须设 DATABASE_URL 指向外部 Postgres，
#   因为那边文件系统只读，SQLite 写不进去
# --------------------------------------------------------------------------
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

if DATABASE_URL:
    DATABASES = {"default": database_from_url(DATABASE_URL)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------
# 国际化
# --------------------------------------------------------------------------
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = os.environ.get("DJANGO_TIME_ZONE", "Asia/Shanghai")
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------
# 静态文件与用户上传（游戏截图、网页版构建包）
#
# Vercel 上 Django 只认 STATIC_ROOT：build 时自动跑 collectstatic，然后把
# 收集结果丢到 CDN，按 STATIC_URL 对外服务。媒体文件没这个待遇，所以把它
# 也挂进 STATICFILES_DIRS（带 media 前缀），collectstatic 时会复制到
# public/static/media/，再在 vercel.json 里把 /media/* 重写过去。
# 这样 wasm 包不进 Python 函数包（500MB 上限），URL 也不用改。
# --------------------------------------------------------------------------
PUBLIC_DIR = BASE_DIR / "public"

STATIC_URL = "/static/"
STATIC_ROOT = PUBLIC_DIR / "static"
STATICFILES_DIRS = [
    BASE_DIR / "static",
    ("media", BASE_DIR / "media"),
]

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# 上传限制：单个游戏包 500MB，避免误传超大文件把磁盘写满
DATA_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024

# --------------------------------------------------------------------------
# 站点信息（页面标题、备案号等可在此修改）
# --------------------------------------------------------------------------
SITE_NAME = os.environ.get("GAMEHUB_SITE_NAME", "GameHub 游戏馆")
SITE_TAGLINE = os.environ.get("GAMEHUB_SITE_TAGLINE", "用 Python 和 Pygame 做出来的游戏集合")
SITE_DESCRIPTION = os.environ.get(
    "GAMEHUB_SITE_DESCRIPTION",
    "一个开箱即用的校园游戏展示平台：打开网页就能看到有哪些游戏、看截图、下载试玩。"
    "全部游戏由同学用 Python + Pygame 编写。",
)
SITE_FOOTER_NOTE = os.environ.get("GAMEHUB_FOOTER_NOTE", "")

# --------------------------------------------------------------------------
# 日志：本地写文件便于排查；Vercel 函数文件系统只读，只能输出到控制台
# --------------------------------------------------------------------------
LOG_TO_FILE = env_bool("DJANGO_LOG_TO_FILE", DEBUG and (BASE_DIR / "logs").is_dir())

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
}

if LOG_TO_FILE:
    LOGGING["handlers"]["file"] = {
        "class": "logging.handlers.RotatingFileHandler",
        "filename": BASE_DIR / "logs" / "gamehub.log",
        "maxBytes": 2 * 1024 * 1024,
        "backupCount": 3,
        "formatter": "simple",
        "encoding": "utf-8",
    }
    LOGGING["root"]["handlers"].append("file")

# 若部署在 Nginx / Caddy 之后，让 Django 正确识别 https 与真实域名
if env_bool("DJANGO_BEHIND_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True

# 允许同源页面被 iframe 嵌入（网页试玩/课堂大屏展示会用得到）
X_FRAME_OPTIONS = "SAMEORIGIN"

if not DEBUG:
    SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", False)
    CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
    SECURE_CONTENT_TYPE_NOSNIFF = True
