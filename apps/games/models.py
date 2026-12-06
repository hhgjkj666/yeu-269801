"""游戏库的数据模型。

设计上刻意保持"薄"：
- 一个游戏 = 一条 Game 记录 + 0~N 张截图；
- 游戏本体是同学用 Python/Pygame 写好后打包出来的 exe（build_file），
  或者用 pygbag 打出来的网页版（web_url）；
- 平台自己不运行游戏，只负责展示、分类、检索和下载计数。
"""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

# 同学投稿的压缩包直接落在仓库的 games\ 下（不进 media/），
# 方便老师用 scripts\import-games.ps1 直接解压、打包。
SUBMISSION_DIR = Path(settings.BASE_DIR) / "games" / "_待审核"
ARCHIVE_DIR = Path(settings.BASE_DIR) / "games" / "_压缩包"

# serverless 环境（Vercel 等）里项目目录是只读的，导入期 mkdir 会抛
# OSError [Errno 30] 直接把整个站点打成 500。那边本来就传不了投稿文件，
# 所以建不出来就跳过——不要在 import 阶段硬失败。
try:
    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass

submission_storage = FileSystemStorage(location=SUBMISSION_DIR)

MAX_ARCHIVE_MB = 100


def upload_cover(instance: "Game", filename: str) -> str:
    suffix = Path(filename).suffix.lower() or ".png"
    return f"covers/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{suffix}"


def upload_build(instance: "Game", filename: str) -> str:
    """打包文件按 slug 分目录存放，方便老师直接去 media/builds 里替换。"""
    suffix = Path(filename).suffix.lower()
    return f"builds/{instance.slug or 'game'}/{uuid.uuid4().hex}{suffix}"


def upload_shot(instance: "Screenshot", filename: str) -> str:
    suffix = Path(filename).suffix.lower() or ".png"
    return f"screenshots/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{suffix}"


def upload_source(instance: "Game", filename: str) -> str:
    suffix = Path(filename).suffix.lower() or ".zip"
    return f"sources/{instance.slug or 'game'}/{uuid.uuid4().hex}{suffix}"


class Category(models.Model):
    """游戏分类，例如「休闲益智」「动作冒险」。"""

    name = models.CharField("名称", max_length=40, unique=True)
    slug = models.SlugField("标识", max_length=50, unique=True, blank=True, allow_unicode=True)
    icon = models.CharField("图标", max_length=8, blank=True, help_text="一个 emoji，例如 🎮")
    description = models.CharField("简介", max_length=120, blank=True)
    order = models.IntegerField("排序", default=0, help_text="数字越小越靠前")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "分类"
        verbose_name_plural = "分类"
        ordering = ("order", "id")

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True) or uuid.uuid4().hex[:8]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return f"{reverse('games:index')}?category={self.slug}"


class GameQuerySet(models.QuerySet):
    def published(self) -> "GameQuerySet":
        return self.filter(is_published=True)

    def with_category(self) -> "GameQuerySet":
        return self.select_related("category")


class Delivery(models.TextChoices):
    """玩家那边「怎么拿到这个游戏」。

    由 Game.save() 自动推断，后台不用手填 —— 以后新收的投稿只要填了网页地址/
    可执行文件/源码包，标记就会自己对上，不用再人工归类。
    """

    WEB = "web", "网页版"
    EXE = "exe", "桌面版 exe"
    SOURCE = "source", "仅源码"
    NONE = "none", "待整理"


class Game(models.Model):
    """一款游戏。"""

    title = models.CharField("游戏名称", max_length=80)
    slug = models.SlugField(
        "网址标识", max_length=90, unique=True, blank=True, allow_unicode=True,
        help_text="留空会自动根据名称生成，例如 snake-arena；中文名称也可以直接用作网址",
    )
    category = models.ForeignKey(
        Category, verbose_name="分类", related_name="games",
        on_delete=models.PROTECT, null=True, blank=True,
    )
    summary = models.CharField("一句话简介", max_length=160, blank=True)
    description = models.TextField(
        "详细介绍", blank=True,
        help_text="支持换行；可用「- 」开头写要点列表。",
    )
    developer = models.CharField("作者", max_length=60, default="学生作品")
    student_id = models.CharField(
        "学号", max_length=20, blank=True, db_index=True,
        help_text="填了就按「学号 · 姓名」在前台署名，列表和详情页都能看到；不填只显示作者名。",
    )
    version = models.CharField("版本", max_length=20, default="v1.0")
    tech = models.CharField("技术栈", max_length=60, default="Python · Pygame")

    accent = models.CharField(
        "主题色", max_length=7, default="#5b8cff",
        help_text="十六进制颜色，例如 #5b8cff，用于没有封面时的渐变卡片",
    )
    cover = models.FileField(
        "封面图", upload_to=upload_cover, blank=True,
        validators=[FileExtensionValidator(["png", "jpg", "jpeg", "webp", "gif", "svg"])],
        help_text="建议 16:9，PNG/JPG/WebP 均可；不传则使用主题色渐变封面",
    )

    build_file = models.FileField(
        "可执行文件", upload_to=upload_build, blank=True,
        validators=[FileExtensionValidator(["exe", "zip", "7z", "tar", "gz", "dmg", "appimage"])],
        help_text="PyInstaller 打包出的 exe / zip。小于 20MB 可以直接放这里，大文件建议填下方网盘链接。",
    )
    download_url = models.URLField("外部下载链接", blank=True, help_text="网盘或对象存储地址，优先级低于上传的文件")
    web_url = models.URLField(
        "网页试玩地址", blank=True,
        help_text="pygbag 打包出的 index.html 地址，填了就会在详情页出现「网页试玩」",
    )
    source_url = models.URLField("源码地址", blank=True, help_text="GitHub / Gitee / 网盘等外部地址")
    source_file = models.FileField(
        "源码包", upload_to=upload_source, blank=True,
        validators=[FileExtensionValidator(["zip"])],
        help_text="上传 zip 源码包；前台下载时会自动加入「启动游戏.bat」等一键运行脚本",
    )

    tags = models.CharField("标签", max_length=120, blank=True, help_text="用逗号分隔，例如：复古,街机,单人")

    delivery = models.CharField(
        "运行形态", max_length=10, choices=Delivery.choices,
        default=Delivery.NONE, editable=False, db_index=True,
        help_text="按网页试玩地址 / 可执行文件 / 源码包自动推断，不用手填",
    )
    triaged = models.BooleanField(
        "已整理", default=False, db_index=True,
        help_text="勾上表示这款已经核对过分类、封面和运行形态；后续批次先筛「未整理」即可",
    )
    triage_note = models.CharField(
        "整理备注", max_length=120, blank=True,
        help_text="一句话记下为什么这样处理，例如：pygbag 拿不到显示设备，只能出 exe",
    )

    is_published = models.BooleanField("已发布", default=True)
    is_featured = models.BooleanField("首页推荐", default=False)
    order = models.IntegerField("排序", default=0, help_text="数字越小越靠前，同排序按发布时间")

    plays = models.PositiveIntegerField("游玩次数", default=0)
    downloads = models.PositiveIntegerField("下载次数", default=0)
    source_downloads = models.PositiveIntegerField("源码下载次数", default=0)
    likes = models.PositiveIntegerField("点赞数", default=0, db_index=True)

    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)
    published_at = models.DateTimeField("发布时间", null=True, blank=True)

    objects = GameQuerySet.as_manager()

    class Meta:
        verbose_name = "游戏"
        verbose_name_plural = "游戏"
        ordering = ("order", "-published_at", "-id")
        indexes = [
            models.Index(fields=["is_published", "-published_at"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self) -> str:
        return self.title

    # ---------------------------------------------------------------- 基础
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._unique_slug()
        if self.is_published and self.published_at is None:
            self.published_at = timezone.now()
        # 运行形态永远跟当前填的字段保持一致：改了网页地址/可执行文件，标记自动跟着变
        self.delivery = self.detect_delivery()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "delivery" not in set(update_fields):
            kwargs["update_fields"] = list(update_fields) + ["delivery"]
        super().save(*args, **kwargs)

    def detect_delivery(self) -> str:
        """按"玩家点开能拿到什么"推断，优先级：网页版 > 可执行文件 > 源码。"""
        if self.web_url:
            return Delivery.WEB
        if self.build_file or self.download_url:
            return Delivery.EXE
        if self.source_file or self.source_url:
            return Delivery.SOURCE
        return Delivery.NONE

    def _unique_slug(self) -> str:
        base = slugify(self.title, allow_unicode=True) or uuid.uuid4().hex[:8]
        base = base[:80]
        candidate = base
        index = 2
        while Game.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
            candidate = f"{base}-{index}"
            index += 1
        return candidate

    def get_absolute_url(self) -> str:
        return reverse("games:detail", args=[self.slug])

    # ---------------------------------------------------------------- 展示辅助
    @property
    def tag_list(self) -> list[str]:
        normalised = self.tags
        for sep in ("，", ";", "；", "|"):
            normalised = normalised.replace(sep, ",")
        return [tag.strip() for tag in normalised.split(",") if tag.strip()]

    @property
    def initial(self) -> str:
        return (self.title or "?").strip()[:1].upper()

    @property
    def author_display(self) -> str:
        """前台署名：有学号就「299820260014 李彦姗」，没有就只显示名字。"""
        name = (self.developer or "").strip() or "学生作品"
        sid = (self.student_id or "").strip()
        return f"{sid} {name}" if sid else name

    @property
    def has_build(self) -> bool:
        return bool(self.build_file or self.download_url)

    @property
    def size_display(self) -> str:
        if not self.build_file:
            return ""
        try:
            size = self.build_file.size
        except (OSError, ValueError):
            return ""
        return human_size(size)

    @property
    def description_lines(self) -> list[str]:
        return [line.strip() for line in (self.description or "").splitlines() if line.strip()]

    @property
    def download_href(self) -> str:
        """详情页按钮统一走这里，保证计数一定被记录。"""
        if self.has_build:
            return reverse("games:download", args=[self.slug])
        return self.source_url or ""

    @property
    def has_source(self) -> bool:
        return bool(self.source_file or self.source_url)

    @property
    def source_href(self) -> str:
        """源码下载同样走一个计数视图：zip 会现场加工成「可一键运行」的版本。"""
        if self.has_source:
            return reverse("games:source", args=[self.slug])
        return ""

    @property
    def cover_url(self) -> str:
        return self.cover.url if self.cover else ""


class Screenshot(models.Model):
    """游戏截图。"""
    game = models.ForeignKey(Game, verbose_name="游戏", related_name="screenshots", on_delete=models.CASCADE)
    image = models.FileField(
        "图片", upload_to=upload_shot,
        validators=[FileExtensionValidator(["png", "jpg", "jpeg", "webp", "gif"])],
    )
    caption = models.CharField("说明", max_length=80, blank=True)
    order = models.IntegerField("排序", default=0)

    class Meta:
        verbose_name = "截图"
        verbose_name_plural = "截图"
        ordering = ("order", "id")

    def __str__(self) -> str:
        return self.caption or f"{self.game} 的截图"


class GameLike(models.Model):
    """一条点赞记录。

    不登录也能点：靠浏览器里的匿名标识（gh_voter cookie）认人，
    同一浏览器对同一款游戏只算一次，再点一次就是取消。
    """

    game = models.ForeignKey(Game, verbose_name="游戏", related_name="likes_set", on_delete=models.CASCADE)
    voter = models.CharField("点赞者标识", max_length=40, db_index=True)
    created_at = models.DateTimeField("点赞时间", auto_now_add=True)

    class Meta:
        verbose_name = "点赞"
        verbose_name_plural = "点赞"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=["game", "voter"], name="uniq_game_voter"),
        ]
        indexes = [models.Index(fields=["game", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.game} ← {self.voter[:8]}"


def human_size(num_bytes: int) -> str:
    """把字节数转成 12.4 MB 这种人类可读的形式。"""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def validate_archive_size(value) -> None:
    limit = MAX_ARCHIVE_MB * 1024 * 1024
    if value.size > limit:
        raise ValidationError(f"压缩包不能超过 {MAX_ARCHIVE_MB} MB，当前 {human_size(value.size)}")


def submission_archive_path(instance: "Submission", filename: str) -> str:
    suffix = Path(filename).suffix.lower() or ".zip"
    stamp = timezone.now().strftime("%Y%m%d-%H%M%S")
    base = slugify(instance.title or "submission", allow_unicode=True)[:40] or "submission"
    return f"{stamp}-{base}-{uuid.uuid4().hex[:6]}{suffix}"


class Submission(models.Model):
    """同学从网页提交的作品，老师审核后进入收件区。

    文件落在仓库的 games\\_待审核\\ 下（不走 media），审核通过时复制一份到
    games\\_压缩包\\，接下来就能用 scripts\\import-games.ps1 解压、打包。
    """

    class Status(models.TextChoices):
        PENDING = "pending", "待审核"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "已退回"

    title = models.CharField("游戏名称", max_length=80)
    category = models.ForeignKey(
        Category, verbose_name="分类", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="submissions",
    )
    student_id = models.CharField(
        "学号", max_length=20, default="",
        help_text="只需要填写学号最后两位",
    )
    student_name = models.CharField("姓名", max_length=30, default="")
    summary = models.CharField("一句话简介", max_length=160, blank=True)
    note = models.TextField("给老师的话", blank=True, help_text="怎么玩、用了什么库、有没有已知问题")

    archive = models.FileField(
        "压缩包", storage=submission_storage, upload_to=submission_archive_path,
        validators=[
            FileExtensionValidator(["zip", "7z", "rar"], message="只接受 .zip / .7z / .rar 压缩包"),
            validate_archive_size,
        ],
        help_text="把整个游戏文件夹压缩后再上传（不要只传 .py）",
    )

    status = models.CharField("状态", max_length=10, choices=Status.choices, default=Status.PENDING)
    review_note = models.CharField("审核备注", max_length=200, blank=True)
    archived_path = models.CharField("归档到收件区的路径", max_length=255, blank=True, editable=False)
    game = models.ForeignKey(
        Game, verbose_name="对应的游戏", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="submissions",
    )

    created_at = models.DateTimeField("提交时间", auto_now_add=True)
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)
    submitter_ip = models.GenericIPAddressField("提交 IP", null=True, blank=True)

    class Meta:
        verbose_name = "投稿"
        verbose_name_plural = "投稿"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.title}（{self.student_id} {self.student_name}）"

    @property
    def status_label(self) -> str:
        return self.get_status_display()

    @property
    def archive_name(self) -> str:
        return Path(self.archive.name).name if self.archive else ""

    @property
    def display_name(self) -> str:
        """公开页面上用的名字：只显示姓名。"""
        return (self.student_name or self.student_id or "").strip()

    # ------------------------------------------------------------------ 审核
    def approve(self, note: str = "") -> Game:
        """通过审核：把压缩包复制进 games\\_压缩包\\，并建一条草稿游戏。"""
        if self.status == self.Status.APPROVED and self.game_id:
            return self.game

        ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
        suffix = Path(self.archive.name).suffix.lower() or ".zip"
        target = ARCHIVE_DIR / f"{slugify(self.title, allow_unicode=True) or 'submission'}{suffix}"
        counter = 2
        while target.exists():
            target = ARCHIVE_DIR / f"{slugify(self.title, allow_unicode=True) or 'submission'}-{counter}{suffix}"
            counter += 1

        try:
            with self.archive.open("rb") as source, target.open("wb") as dest:
                shutil.copyfileobj(source, dest)
        except OSError:
            target = None

        game = Game.objects.create(
            title=self.title,
            category=self.category,
            summary=self.summary,
            description=self.note,
            # 署名：姓名 + 学号一起带过去，前台会显示成「学号 姓名」
            developer=self.display_name,
            student_id=(self.student_id or "").strip(),
            is_published=False,
            order=90,
        )

        self.status = self.Status.APPROVED
        self.reviewed_at = timezone.now()
        self.review_note = note
        self.game = game
        if target is not None:
            try:
                self.archived_path = str(target.relative_to(Path(settings.BASE_DIR)))
            except ValueError:
                self.archived_path = str(target)
        self.save()
        return game

    def reject(self, note: str = "") -> None:
        self.status = self.Status.REJECTED
        self.reviewed_at = timezone.now()
        self.review_note = note
        self.save(update_fields=["status", "reviewed_at", "review_note"])
