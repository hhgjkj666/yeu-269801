"""后台管理：老师日常只需要用这一页维护游戏库。"""

from __future__ import annotations

from django.contrib import admin
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.html import format_html

from .models import Category, Game, GameLike, Screenshot, Submission


class ScreenshotInline(admin.TabularInline):
    model = Screenshot
    extra = 1
    fields = ("image", "caption", "order")
    verbose_name = "截图"
    verbose_name_plural = "游戏截图（可拖多张）"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "slug", "game_total", "order")
    list_editable = ("order",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="已发布游戏")
    def game_total(self, obj: Category) -> int:
        return getattr(obj, "game_total", 0) or 0

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(game_total=Count("games", filter=Q(games__is_published=True)))
        )


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = (
        "title", "thumb", "author_col", "delivery_badge", "triaged_badge", "category",
        "version", "is_published", "is_featured",
        "plays", "likes", "downloads", "order", "updated_at",
    )
    list_display_links = ("title",)
    list_editable = ("is_published", "is_featured", "order")
    list_filter = ("delivery", "triaged", "is_published", "is_featured", "category", "created_at")
    search_fields = ("title", "summary", "description", "tags", "developer", "student_id")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ScreenshotInline]
    date_hierarchy = "created_at"
    save_on_top = True
    actions = (
        "make_triaged", "make_untriaged",
        "make_published", "make_unpublished", "make_featured", "make_unfeatured",
    )

    fieldsets = (
        ("基本信息", {
            "fields": ("title", "slug", "category", "summary", "developer", "student_id", "version", "tech", "tags"),
        }),
        ("整理标记", {
            "fields": ("delivery", "triaged", "triage_note"),
            "description": "「运行形态」由下面的地址/文件自动推断；核对完分类、封面和运行方式后勾上「已整理」，"
                           "下批投稿只要筛「未整理」就知道哪些还没处理。",
        }),
        ("介绍与封面", {
            "fields": ("description", "accent", "cover", "cover_preview"),
        }),
        ("游戏文件", {
            "fields": ("build_file", "download_url", "web_url", "size_display"),
            "description": "小文件（<20MB）直接上传；大文件建议放到网盘/对象存储后填「外部下载链接」。",
        }),
        ("源码（可选）", {
            "fields": ("source_file", "source_url", "source_downloads"),
            "description": "上传 zip 源码包后，前台下载时会自动加入「启动游戏.bat」等一键运行脚本。",
        }),
        ("发布设置", {
            "fields": ("is_published", "is_featured", "order", "published_at", "plays", "downloads"),
        }),
        ("时间", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    readonly_fields = (
        "cover_preview", "size_display", "created_at", "updated_at",
        "plays", "downloads", "source_downloads", "delivery",
    )

    # --------------------------------------------------------- 一眼看懂的标记
    DELIVERY_STYLE = {
        "web": ("网页版", "#1a7f37", "#dafbe1"),
        "exe": ("桌面版 exe", "#0969da", "#ddf4ff"),
        "source": ("仅源码", "#6e7781", "#f6f8fa"),
        "none": ("待整理", "#cf222e", "#ffebe9"),
    }

    @admin.display(description="运行形态", ordering="delivery")
    def delivery_badge(self, obj: Game) -> str:
        label, fg, bg = self.DELIVERY_STYLE.get(obj.delivery, self.DELIVERY_STYLE["none"])
        return format_html(
            '<span style="display:inline-block;padding:1px 8px;border-radius:10px;'
            'font-size:12px;font-weight:600;color:{};background:{};border:1px solid {}33;'
            'white-space:nowrap;">{}</span>',
            fg, bg, fg, label,
        )

    @admin.display(description="整理状态", ordering="triaged", boolean=False)
    def triaged_badge(self, obj: Game) -> str:
        if obj.triaged:
            return format_html(
                '<span style="color:#1a7f37;font-weight:600;white-space:nowrap;">{}</span>',
                "✔ 已整理",
            )
        return format_html(
            '<span style="color:#9a6700;white-space:nowrap;">{}</span>', "○ 未整理"
        )

    @admin.display(description="封面")
    def thumb(self, obj: Game) -> str:
        if obj.cover:
            return format_html(
                '<img src="{}" style="height:34px;width:60px;object-fit:cover;border-radius:4px;" />',
                obj.cover.url,
            )
        return format_html(
            '<span style="display:inline-block;height:34px;width:60px;border-radius:4px;'
            'background:linear-gradient(135deg,{0},{0}55);"></span>',
            obj.accent,
        )

    @admin.display(description="作者", ordering="developer")
    def author_col(self, obj: Game) -> str:
        if obj.student_id:
            return format_html(
                '<span style="white-space:nowrap;">{} <strong>{}</strong></span>',
                obj.student_id, obj.developer,
            )
        return format_html('<span style="color:#9a6700;">{}（缺学号）</span>', obj.developer)

    @admin.display(description="封面预览")
    def cover_preview(self, obj: Game) -> str:
        if obj.cover:
            return format_html(
                '<img src="{}" style="max-width:320px;border-radius:10px;" />', obj.cover.url
            )
        return "未上传封面，前台会使用下面的主题色生成渐变卡片。"

    @admin.display(description="文件大小")
    def size_display(self, obj: Game) -> str:
        return obj.size_display or "—"

    # ------------------------------------------------------------- 批量操作
    @admin.action(description="标记为已整理")
    def make_triaged(self, request, queryset):
        updated = queryset.update(triaged=True)
        self.message_user(request, f"已标记 {updated} 款为「已整理」")

    @admin.action(description="取消「已整理」标记")
    def make_untriaged(self, request, queryset):
        updated = queryset.update(triaged=False)
        self.message_user(request, f"已取消 {updated} 款的整理标记")

    @admin.action(description="上架选中游戏")
    def make_published(self, request, queryset):
        updated = queryset.update(is_published=True, published_at=timezone.now())
        self.message_user(request, f"已上架 {updated} 款游戏")

    @admin.action(description="下架选中游戏")
    def make_unpublished(self, request, queryset):
        updated = queryset.update(is_published=False)
        self.message_user(request, f"已下架 {updated} 款游戏")

    @admin.action(description="设为首页推荐")
    def make_featured(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, f"已推荐 {updated} 款游戏")

    @admin.action(description="取消首页推荐")
    def make_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False)
        self.message_user(request, f"已取消推荐 {updated} 款游戏")


admin.site.site_url = "/"


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    """同学从网页提交的作品：审核通过就复制进 games\\_压缩包\\。"""

    list_display = ("title", "student_id", "student_name", "category", "status", "archive_name", "created_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("title", "student_id", "student_name", "summary", "note")
    date_hierarchy = "created_at"
    actions = ("approve_selected", "reject_selected")

    fieldsets = (
        ("同学填写的信息", {
            "fields": ("title", "category", "student_id", "student_name", "summary", "note"),
        }),
        ("压缩包", {
            "fields": ("archive", "archive_path_display"),
            "description": "文件统一放在仓库的 games\\_待审核\\ 下，审核通过后会复制一份到 games\\_压缩包\\。",
        }),
        ("审核", {
            "fields": ("status", "review_note", "reviewed_at", "game", "created_at", "submitter_ip"),
            "description": "把「状态」改成「已通过」并保存，就会自动建一条草稿游戏并把压缩包复制到收件区。",
        }),
    )

    readonly_fields = ("archive_path_display", "reviewed_at", "game", "created_at", "submitter_ip")

    @admin.display(description="文件所在位置")
    def archive_path_display(self, obj: Submission) -> str:
        if not obj.archive:
            return "—"
        try:
            return str(obj.archive.path)
        except (ValueError, OSError):
            return obj.archive.name

    def save_model(self, request, obj, form, change):
        previous_status = None
        if change and "status" in form.changed_data:
            previous_status = Submission.objects.filter(pk=obj.pk).values_list("status", flat=True).first()

        if obj.status == Submission.Status.APPROVED and previous_status != Submission.Status.APPROVED:
            obj.save()
            obj.approve(note=obj.review_note)
            self.message_user(request, "已通过审核：压缩包已复制到 games\\_压缩包\\，并创建了草稿游戏。")
            return
        if obj.status == Submission.Status.REJECTED and previous_status != Submission.Status.REJECTED:
            obj.save()
            obj.reject(note=obj.review_note)
            return
        super().save_model(request, obj, form, change)

    # ------------------------------------------------------------- 批量操作
    @admin.action(description="通过选中的投稿")
    def approve_selected(self, request, queryset):
        done = 0
        for submission in queryset:
            if submission.status != Submission.Status.APPROVED:
                submission.approve(note="批量通过")
                done += 1
        self.message_user(request, f"已通过 {done} 个，压缩包已复制到 games\\_压缩包\\")

    @admin.action(description="退回选中的投稿")
    def reject_selected(self, request, queryset):
        done = 0
        for submission in queryset:
            if submission.status != Submission.Status.REJECTED:
                submission.reject(note="批量退回，请补充说明后重新提交")
                done += 1
        self.message_user(request, f"已退回 {done} 个")


@admin.register(GameLike)
class GameLikeAdmin(admin.ModelAdmin):
    """点赞记录：主要是防止刷票时看一眼来源，平时不用管。"""

    list_display = ("game", "voter_short", "created_at")
    list_filter = ("created_at",)
    search_fields = ("game__title", "voter")
    date_hierarchy = "created_at"
    readonly_fields = ("game", "voter", "created_at")

    @admin.display(description="点赞者")
    def voter_short(self, obj: GameLike) -> str:
        return f"{obj.voter[:8]}…"

    def has_add_permission(self, request) -> bool:
        return False
