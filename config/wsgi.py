"""WSGI 入口，供 gunicorn / waitress / IIS 等服务器调用。"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()
