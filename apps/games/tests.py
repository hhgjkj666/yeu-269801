"""自动化测试：覆盖前台浏览、搜索筛选、计数接口与后台权限。

运行：python manage.py test
"""

from __future__ import annotations

import io
import shutil
import tempfile
import zipfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from . import models as game_models
from .models import Category, Game, Submission, human_size

# 测试产生的上传文件放在项目目录内，避免被系统临时目录的权限挡住
MEDIA_ROOT = settings.BASE_DIR / "test-media"
MEDIA_ROOT.mkdir(exist_ok=True)


def build_zip(files: dict[str, str]) -> bytes:
    """在内存里拼一个 zip，用来模拟老师上传的源码包。"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class PublicPagesTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.category = Category.objects.create(name="休闲益智", slug="casual", icon="🎯", order=1)
        self.published = Game.objects.create(
            title="霓虹贪吃蛇", category=self.category, summary="经典重制",
            description="很好玩", tags="街机,复古", is_published=True,
            download_url="https://example.com/neon-snake.zip",
        )
        self.draft = Game.objects.create(
            title="未完成的作品", category=self.category, is_published=False,
        )

    def test_index_lists_only_published(self):
        response = self.client.get(reverse("games:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "霓虹贪吃蛇")
        self.assertNotContains(response, "未完成的作品")
        self.assertEqual(response.context["total"], 1)

    def test_index_shows_category_counts(self):
        response = self.client.get(reverse("games:index"))
        self.assertEqual(response.context["categories"][0].game_count, 1)

    def test_search_by_title(self):
        response = self.client.get(reverse("games:index"), {"q": "贪吃"})
        self.assertEqual(response.context["total"], 1)
        self.assertContains(response, "贪吃蛇")

    def test_search_by_tag_and_author(self):
        self.assertEqual(self.client.get(reverse("games:index"), {"q": "街机"}).context["total"], 1)
        self.assertEqual(self.client.get(reverse("games:index"), {"q": "测试作者"}).context["total"], 0)

    def test_search_no_result_shows_empty_state(self):
        response = self.client.get(reverse("games:index"), {"q": "不存在的游戏"})
        self.assertEqual(response.context["total"], 0)
        self.assertContains(response, "这里还空着")

    def test_category_filter(self):
        other = Category.objects.create(name="射击", slug="shooter")
        Game.objects.create(title="像素弹幕", category=other, is_published=True)
        response = self.client.get(reverse("games:index"), {"category": "shooter"})
        self.assertEqual(response.context["total"], 1)
        self.assertContains(response, "像素弹幕")
        self.assertNotContains(response, "霓虹贪吃蛇")

    def test_sort_by_name(self):
        Game.objects.create(title="阿尔法", category=self.category, is_published=True)
        response = self.client.get(reverse("games:index"), {"sort": "name"})
        titles = [game.title for game in response.context["games"]]
        self.assertEqual(titles[0], "阿尔法")

    def test_detail_page(self):
        response = self.client.get(self.published.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "霓虹贪吃蛇")
        self.assertContains(response, "下载并开始游戏")

    def test_draft_detail_returns_404(self):
        response = self.client.get(self.draft.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_random_redirects_to_a_published_game(self):
        response = self.client.get(reverse("games:random"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(self.published.get_absolute_url(), response["Location"])

    def test_help_and_health(self):
        self.assertEqual(self.client.get(reverse("games:admin_help")).status_code, 200)
        payload = self.client.get(reverse("games:healthz")).json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["games"], 1)

    def test_unknown_slug_uses_404_template(self):
        response = self.client.get("/g/does-not-exist/")
        self.assertEqual(response.status_code, 404)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class DetailActionTests(TestCase):
    """详情页的按钮要随「有没有 exe / 有没有网页版」变化。"""

    def setUp(self):
        self.category = Category.objects.create(name="休闲益智", slug="casual")

    def make(self, **kwargs) -> Game:
        return Game.objects.create(title=f"按钮测试{len(kwargs)}", category=self.category, **kwargs)

    def test_only_web_version_shows_web_button(self):
        game = self.make(web_url="https://example.com/play/index.html")
        response = self.client.get(game.get_absolute_url())
        self.assertContains(response, "开始游戏")
        self.assertNotContains(response, "游戏包整理中")
        self.assertNotContains(response, "下载并开始游戏")

    def test_only_exe_shows_download_button(self):
        game = self.make(download_url="https://example.com/game.zip")
        response = self.client.get(game.get_absolute_url())
        self.assertContains(response, "下载并开始游戏")
        self.assertNotContains(response, "网页试玩")

    def test_both_versions_show_both_buttons(self):
        game = self.make(download_url="https://example.com/game.zip", web_url="https://example.com/play/")
        response = self.client.get(game.get_absolute_url())
        self.assertContains(response, "下载并开始游戏")
        self.assertContains(response, "网页试玩")

    def test_nothing_available_shows_pending_state(self):
        game = self.make()
        response = self.client.get(game.get_absolute_url())
        self.assertContains(response, "游戏包整理中")


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class CounterTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="休闲益智", slug="casual")
        self.game = Game.objects.create(
            title="计数游戏", category=self.category, is_published=True,
            download_url="https://example.com/game.zip",
        )

    def test_play_post_increments_and_returns_json(self):
        response = self.client.post(
            reverse("games:play", args=[self.game.slug]),
            headers={"x-requested-with": "XMLHttpRequest"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["plays"], 1)
        self.game.refresh_from_db()
        self.assertEqual(self.game.plays, 1)

    def test_play_redirects_without_ajax(self):
        response = self.client.post(reverse("games:play", args=[self.game.slug]))
        self.assertEqual(response.status_code, 302)

    def test_play_rejects_get(self):
        response = self.client.get(reverse("games:play", args=[self.game.slug]))
        self.assertEqual(response.status_code, 405)

    def test_download_counts_and_redirects(self):
        response = self.client.get(reverse("games:download", args=[self.game.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://example.com/game.zip")
        self.game.refresh_from_db()
        self.assertEqual(self.game.downloads, 1)

    def test_download_without_file_falls_back_to_detail(self):
        game = Game.objects.create(title="空包", category=self.category, is_published=True)
        response = self.client.get(reverse("games:download", args=[game.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], game.get_absolute_url())

    def test_hidden_game_counters_are_404(self):
        self.game.is_published = False
        self.game.save()
        self.assertEqual(self.client.post(reverse("games:play", args=[self.game.slug])).status_code, 404)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class ModelTests(TestCase):
    def test_slug_is_generated_and_unique(self):
        first = Game.objects.create(title="Space Runner")
        second = Game.objects.create(title="Space Runner")
        self.assertEqual(first.slug, "space-runner")
        self.assertEqual(second.slug, "space-runner-2")

    def test_published_at_set_on_first_publish(self):
        game = Game.objects.create(title="发布测试", is_published=False)
        self.assertIsNone(game.published_at)
        game.is_published = True
        game.save()
        self.assertIsNotNone(game.published_at)

    def test_tag_list_handles_chinese_separators(self):
        game = Game.objects.create(title="标签测试", tags="街机，复古；双人")
        self.assertEqual(game.tag_list, ["街机", "复古", "双人"])

    def test_human_size(self):
        self.assertEqual(human_size(512), "512 B")
        self.assertEqual(human_size(2048), "2 KB")
        self.assertEqual(human_size(12 * 1024 * 1024), "12.0 MB")

    def test_size_display_empty_without_file(self):
        game = Game.objects.create(title="无文件")
        self.assertEqual(game.size_display, "")
        self.assertFalse(game.has_build)

    def test_has_build_when_file_uploaded(self):
        upload = SimpleUploadedFile("game.zip", b"fake-zip-bytes")
        game = Game.objects.create(title="有文件", build_file=upload)
        self.assertTrue(game.has_build)
        self.assertEqual(game.size_display, "14 B")

    def test_category_absolute_url(self):
        category = Category.objects.create(name="动作冒险")
        self.assertIn("category=", category.get_absolute_url())


class AdminTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="休闲益智", slug="casual")
        self.game = Game.objects.create(title="后台测试", category=self.category)

    def test_admin_requires_login(self):
        response = self.client.get(reverse("admin:games_game_changelist"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_staff_can_open_game_admin(self):
        user = get_user_model().objects.create_superuser("teacher", "t@example.com", "pw12345678")
        self.client.force_login(user)
        response = self.client.get(reverse("admin:games_game_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "后台测试")

    def test_admin_add_page_renders(self):
        user = get_user_model().objects.create_superuser("teacher2", "t2@example.com", "pw12345678")
        self.client.force_login(user)
        response = self.client.get(reverse("admin:games_game_add"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "游戏名称")


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class SourceDownloadTests(TestCase):
    """源码下载：要现场注入一键运行脚本，并且挡住不安全的 zip 条目。"""

    def setUp(self):
        self.category = Category.objects.create(name="休闲益智", slug="casual")

    def make_source_game(self, files: dict[str, str], **kwargs) -> Game:
        game = Game.objects.create(title="源码游戏", category=self.category, **kwargs)
        game.source_file.save("src.zip", SimpleUploadedFile("src.zip", build_zip(files)), save=True)
        return game

    def fetch_zip(self, game: Game) -> tuple[object, set[str], zipfile.ZipFile]:
        response = self.client.get(reverse("games:source", args=[game.slug]))
        body = b"".join(response.streaming_content)
        archive = zipfile.ZipFile(io.BytesIO(body))
        return response, set(archive.namelist()), archive

    def test_download_injects_launcher_and_counts(self):
        game = self.make_source_game({"main.py": "import pygame\nprint('hi')\n"})
        response, names, archive = self.fetch_zip(game)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        self.assertIn("attachment", response["Content-Disposition"])

        self.assertIn("main.py", names)
        self.assertIn("启动.bat", names)
        self.assertIn("运行说明.txt", names)

        bat = archive.read("启动.bat").decode("utf-8")
        self.assertIn('cd /d "%~dp0"', bat)
        self.assertIn('python "main.py"', bat)
        self.assertIn("py -3", bat)
        self.assertIn("if not errorlevel 1 goto done", bat)

        readme = archive.read("运行说明.txt").decode("utf-8")
        self.assertIn("main.py", readme)

        game.refresh_from_db()
        self.assertEqual(game.source_downloads, 1)

    def test_assets_are_preserved(self):
        game = self.make_source_game({
            "main.py": "import pygame\n",
            "assets/bg.png": "\x89PNG fake",
            "assets/hit.wav": "RIFF fake",
        })
        _, names, _ = self.fetch_zip(game)
        self.assertIn("assets/bg.png", names)
        self.assertIn("assets/hit.wav", names)

    def test_nested_entry_hint(self):
        game = self.make_source_game({
            "贪吃蛇/main.py": "import pygame\n",
            "贪吃蛇/util.py": "VALUE = 1\n",
        })
        _, names, archive = self.fetch_zip(game)
        self.assertIn("贪吃蛇/main.py", names)
        bat = archive.read("启动.bat").decode("utf-8")
        self.assertIn('cd "贪吃蛇"', bat)
        self.assertIn('python "main.py"', bat)
        readme = archive.read("运行说明.txt").decode("utf-8")
        self.assertIn("贪吃蛇/main.py", readme)

    def test_unsafe_and_junk_entries_dropped(self):
        game = self.make_source_game({
            "main.py": "import pygame\n",
            "../evil.py": "print('bad')\n",
            "__MACOSX/._main.py": "junk",
            "__pycache__/main.cpython-313.pyc": "junk",
        })
        _, names, _ = self.fetch_zip(game)
        self.assertIn("main.py", names)
        self.assertNotIn("../evil.py", names)
        self.assertFalse(any(name.startswith("__MACOSX") for name in names))
        self.assertFalse(any("__pycache__" in name for name in names))

    def test_entry_detected_by_pygame_import(self):
        game = self.make_source_game({"游戏.py": "import pygame\npygame.init()\n"})
        _, _, archive = self.fetch_zip(game)
        self.assertIn('python "游戏.py"', archive.read("启动.bat").decode("utf-8"))

    def test_source_url_redirects_and_counts(self):
        game = Game.objects.create(
            title="外链源码", category=self.category,
            source_url="https://github.com/example/game",
        )
        response = self.client.get(reverse("games:source", args=[game.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://github.com/example/game")
        game.refresh_from_db()
        self.assertEqual(game.source_downloads, 1)

    def test_no_source_redirects_back_to_detail(self):
        game = Game.objects.create(title="没有源码", category=self.category)
        response = self.client.get(reverse("games:source", args=[game.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], game.get_absolute_url())

    def test_oversized_package_falls_back_to_raw_file(self):
        from unittest import mock

        game = self.make_source_game({"main.py": "import pygame\n"})
        with mock.patch("apps.games.packaging.MAX_ZIP_BYTES", 10):
            response = self.client.get(reverse("games:source", args=[game.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], game.source_file.url)
        game.refresh_from_db()
        self.assertEqual(game.source_downloads, 1)

    def test_detail_page_shows_source_button(self):
        game = self.make_source_game(
            {"main.py": "import pygame\n"},
            download_url="https://example.com/game.zip",
        )
        response = self.client.get(game.get_absolute_url())
        self.assertContains(response, "源码")
        self.assertContains(response, "启动.bat")

    def test_source_only_game_shows_primary_source_button(self):
        game = self.make_source_game({"main.py": "import pygame\n"})
        response = self.client.get(game.get_absolute_url())
        self.assertContains(response, "下载源码")
        self.assertNotContains(response, "游戏包整理中")

    def test_web_version_button_comes_first(self):
        game = self.make_source_game(
            {"main.py": "import pygame\n"},
            download_url="https://example.com/game.zip",
            web_url="https://example.com/play/",
        )
        body = self.client.get(game.get_absolute_url()).content.decode("utf-8")
        play_at = body.find("开始游戏")
        download_at = body.find("下载并开始游戏")
        self.assertGreater(play_at, 0)
        self.assertGreater(download_at, 0)
        self.assertLess(play_at, download_at)


class SubmissionTests(TestCase):
    """同学投稿：上传 → 待审核 → 通过后进收件区。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="test-submissions-", dir=settings.BASE_DIR))
        self.upload_dir = self.tmp / "uploads"
        self.archive_dir = self.tmp / "archived"
        self.archive_dir.mkdir(parents=True, exist_ok=True)

        self.field = Submission._meta.get_field("archive")
        self._original_storage = self.field.storage
        self.field.storage = FileSystemStorage(location=self.upload_dir)

        self._original_archive_dir = game_models.ARCHIVE_DIR
        game_models.ARCHIVE_DIR = self.archive_dir

        self.category = Category.objects.create(name="休闲益智", slug="casual")

    def tearDown(self):
        self.field.storage = self._original_storage
        game_models.ARCHIVE_DIR = self._original_archive_dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def payload(self, **overrides):
        data = {
            "title": "我的小游戏",
            "category": self.category.pk,
            "student_id": "23",
            "student_name": "张三",
            "summary": "一个很好玩的小游戏",
            "note": "用 pygame 写的，方向键移动。",
            "archive": SimpleUploadedFile("game.zip", build_zip({"main.py": "print(1)"}), content_type="application/zip"),
        }
        data.update(overrides)
        return data

    def test_form_page_renders(self):
        response = self.client.get(reverse("games:submit"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "提交我的游戏")
        self.assertContains(response, "提交审核")

    def test_valid_submission_goes_pending(self):
        response = self.client.post(reverse("games:submit"), self.payload())
        self.assertEqual(response.status_code, 302)

        submission = Submission.objects.get()
        self.assertEqual(submission.status, Submission.Status.PENDING)
        self.assertTrue(submission.archive.name.endswith(".zip"))
        self.assertTrue(Path(submission.archive.path).exists())
        self.assertIn("提交成功", self.client.get(response["Location"]).content.decode("utf-8"))

    def test_archive_must_be_an_archive(self):
        response = self.client.post(reverse("games:submit"), self.payload(
            archive=SimpleUploadedFile("main.py", b"print(1)", content_type="text/plain"),
        ))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "只接受")
        self.assertFalse(Submission.objects.exists())

    def test_oversized_archive_rejected(self):
        original = game_models.MAX_ARCHIVE_MB
        game_models.MAX_ARCHIVE_MB = 0
        try:
            response = self.client.post(reverse("games:submit"), self.payload())
        finally:
            game_models.MAX_ARCHIVE_MB = original
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Submission.objects.exists())

    def test_honeypot_blocks_bots(self):
        response = self.client.post(reverse("games:submit"), self.payload(website="http://spam.example.com"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Submission.objects.exists())

    def test_rate_limit_per_ip(self):
        for index in range(3):
            Submission.objects.create(
                title=f"旧投稿{index}", student_id="01", student_name="某人",
                submitter_ip="127.0.0.1",
                archive=SimpleUploadedFile(f"old{index}.zip", b"PK"),
            )
        response = self.client.post(reverse("games:submit"), self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "提交太频繁")
        self.assertEqual(Submission.objects.count(), 3)

    def test_approve_creates_draft_game_and_copies_archive(self):
        self.client.post(reverse("games:submit"), self.payload())
        submission = Submission.objects.get()

        game = submission.approve(note="可以上架")

        submission.refresh_from_db()
        self.assertEqual(submission.status, Submission.Status.APPROVED)
        self.assertEqual(submission.game_id, game.pk)
        self.assertFalse(game.is_published)
        self.assertEqual(game.title, "我的小游戏")
        self.assertEqual(game.developer, "张三")  # 公开页面不显示学号

        archived = self.archive_dir / Path(submission.archived_path).name
        self.assertTrue(archived.exists())
        self.assertTrue(archived.read_bytes().startswith(b"PK"))

    def test_reject_marks_status(self):
        self.client.post(reverse("games:submit"), self.payload())
        submission = Submission.objects.get()
        submission.reject(note="素材没打包进去")
        submission.refresh_from_db()
        self.assertEqual(submission.status, Submission.Status.REJECTED)
        self.assertIn("素材", submission.review_note)

    def test_display_name_uses_student_name_only(self):
        submission = Submission(title="x", student_id="23", student_name="张三")
        self.assertEqual(submission.display_name, "张三")
        # 没填姓名时退回学号，避免空着
        self.assertEqual(Submission(title="x", student_id="23", student_name="").display_name, "23")

    def test_admin_approve_action(self):
        user = get_user_model().objects.create_superuser("teacher", "t@example.com", "pw12345678")
        self.client.force_login(user)
        self.client.post(reverse("games:submit"), self.payload())
        submission = Submission.objects.get()

        response = self.client.post(
            reverse("admin:games_submission_changelist"),
            {"action": "approve_selected", "_selected_action": [submission.pk]},
            follow=True,
        )
        submission.refresh_from_db()
        self.assertEqual(submission.status, Submission.Status.APPROVED)
        self.assertTrue(Game.objects.filter(title="我的小游戏").exists())
        self.assertEqual(response.status_code, 200)
