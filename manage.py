#!/usr/bin/env python
"""Django 命令行入口。

用法示例：
    python manage.py runserver
    python manage.py migrate
    python manage.py seed_demo
"""

import os
import sys


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:  # pragma: no cover - 仅环境缺失时触发
        raise ImportError(
            "无法导入 Django，请先激活虚拟环境并执行 pip install -r requirements.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
