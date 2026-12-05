"""前台视图：列表页、详情页、游玩/下载计数。"""

from __future__ import annotations

import random
import uuid
from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Count, F, Q, Sum
from django.http import FileResponse, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import SubmissionForm
from .models import MAX_ARCHIVE_MB, Category, Game, GameLike, Submission
from .packaging import SourceTooLarge, build_runnable_zip

MAX_SUBMISSIONS_PER_HOUR = 3

PAGE_SIZE = 12

SORT_OPTIONS = [
    ("hot", "最受欢迎"),
    ("liked", "最多点赞"),
    ("new", "最新上架"),
    ("name", "名称排序"),
]

SORT_FIELDS = {
    "hot": ("-plays", "-downloads", "-published_at", "-id"),
    "liked": ("-likes", "-plays", "-published_at", "-id"),
    "new": ("-published_at", "-id"),
    "name": ("title", "id"),
}

VOTER_COOKIE = "gh_voter"
VOTER_AGE = 400 * 24 * 3600  # 一年多，够用了；清 cookie 也只是能多点一次


def _voter_id(request: HttpRequest) -> str:
    """拿一个匿名点赞标识：优先读 cookie，没有就发一个新的。"""
    voter = (request.COOKIES.get(VOTER_COOKIE) or "").strip()
    if voter and len(voter) <= 40:
        return voter
    return uuid.uuid4().hex


def _liked_pks(request: HttpRequest, games) -> set[int]:
    """当前浏览器点过赞的游戏 id 集合，列表页一次查完，不要每张卡都查库。"""
    voter = (request.COOKIES.get(VOTER_COOKIE) or "").strip()
    if not voter:
        return set()
    ids = [g.pk for g in games]
    if not ids:
        return set()
    return set(GameLike.objects.filter(voter=voter, game_id__in=ids).values_list("game_id", flat=True))


def _categories_with_counts():
    """前台筛选条只显示「真的有游戏」的分类 —— 空分类留给以后投稿用，不占地方。"""
    return (
        Category.objects.annotate(
            game_count=Count("games", filter=Q(games__is_published=True))
        )
        .filter(game_count__gt=0)
        .order_by("order", "id")
    )


def index(request: HttpRequest) -> HttpResponse:
    keyword = (request.GET.get("q") or "").strip()
    category_slug = (request.GET.get("category") or "").strip()
    sort = (request.GET.get("sort") or "hot").strip()
    if sort not in SORT_FIELDS:
        sort = "hot"

    games = Game.objects.published().with_category()

    if keyword:
        games = games.filter(
            Q(title__icontains=keyword)
            | Q(summary__icontains=keyword)
            | Q(tags__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(developer__icontains=keyword)
        )

    active_category = None
    if category_slug:
        active_category = Category.objects.filter(slug=category_slug).first()
        if active_category:
            games = games.filter(category=active_category)

    games = games.order_by(*SORT_FIELDS[sort])

    paginator = Paginator(games, PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))

    featured = (
        Game.objects.published().with_category().filter(is_featured=True).first()
        or Game.objects.published().with_category().first()
    )

    context = {
        "page_obj": page_obj,
        "games": page_obj.object_list,
        "total": paginator.count,
        "site_total": Game.objects.published().count(),
        "total_likes": Game.objects.published().aggregate(n=Sum("likes"))["n"] or 0,
        "keyword": keyword,
        "sort": sort,
        "sort_options": SORT_OPTIONS,
        "categories": _categories_with_counts(),
        "active_category": active_category,
        "featured": featured,
        "is_filtered": bool(keyword or active_category),
        "page_title": _page_title(keyword, active_category),
        "liked_ids": _liked_pks(request, page_obj.object_list),
    }
    response = render(request, "games/index.html", context)
    if not request.COOKIES.get(VOTER_COOKIE):
        response.set_cookie(VOTER_COOKIE, _voter_id(request), max_age=VOTER_AGE, samesite="Lax")
    return response


def _page_title(keyword: str, category: Category | None) -> str:
    if keyword:
        return f"搜索「{keyword}」"
    if category:
        return category.name
    return "全部游戏"


def detail(request: HttpRequest, slug: str) -> HttpResponse:
    game = get_object_or_404(
        Game.objects.published().with_category().prefetch_related("screenshots"),
        slug=slug,
    )
    related = (
        Game.objects.published().with_category()
        .exclude(pk=game.pk)
        .filter(category=game.category)
        .order_by("-plays", "-published_at")[:4]
        if game.category_id
        else Game.objects.none()
    )
    if not related:
        related = (
            Game.objects.published().with_category()
            .exclude(pk=game.pk)
            .order_by("-published_at")[:4]
        )

    context = {
        "game": game,
        "related": related,
        "screenshots": list(game.screenshots.all()),
        "page_title": game.title,
        "page_description": game.summary,
        "og_image": game.cover_url,
        "liked": _liked_pks(request, [game]) != set(),
    }
    response = render(request, "games/detail.html", context)
    if not request.COOKIES.get(VOTER_COOKIE):
        response.set_cookie(VOTER_COOKIE, _voter_id(request), max_age=VOTER_AGE, samesite="Lax")
    return response


@require_POST
def like(request: HttpRequest, slug: str) -> HttpResponse:
    """点赞 / 取消点赞。同一浏览器同一款游戏只算一次。"""
    game = get_object_or_404(Game.objects.published(), slug=slug)
    voter = _voter_id(request)

    existing = GameLike.objects.filter(game=game, voter=voter).first()
    if existing:
        existing.delete()
        Game.objects.filter(pk=game.pk, likes__gt=0).update(likes=F("likes") - 1)
        liked = False
    else:
        _, created = GameLike.objects.get_or_create(game=game, voter=voter)
        if created:
            Game.objects.filter(pk=game.pk).update(likes=F("likes") + 1)
        liked = True

    game.refresh_from_db(fields=["likes"])
    if _wants_json(request):
        payload = {"ok": True, "liked": liked, "likes": game.likes}
        response = JsonResponse(payload)
        if not request.COOKIES.get(VOTER_COOKIE):
            response.set_cookie(VOTER_COOKIE, voter, max_age=VOTER_AGE, samesite="Lax")
        return response
    return redirect(game.get_absolute_url())


@require_POST
def play(request: HttpRequest, slug: str) -> HttpResponse:
    """记录一次「开始游戏」点击，返回最新次数供前端就地更新。"""
    game = get_object_or_404(Game.objects.published(), slug=slug)
    Game.objects.filter(pk=game.pk).update(plays=F("plays") + 1)
    game.refresh_from_db(fields=["plays"])

    if _wants_json(request):
        return JsonResponse({"ok": True, "plays": game.plays})
    return redirect(game.get_absolute_url())


@require_GET
def download(request: HttpRequest, slug: str) -> HttpResponse:
    """下载计数 + 302 跳转到真实文件（或外部网盘）。"""
    game = get_object_or_404(Game.objects.published(), slug=slug)
    target = ""
    if game.build_file:
        target = game.build_file.url
    elif game.download_url:
        target = game.download_url

    if not target:
        return redirect(game.get_absolute_url())

    Game.objects.filter(pk=game.pk).update(downloads=F("downloads") + 1)
    return redirect(target)


@require_GET
def source(request: HttpRequest, slug: str) -> HttpResponse:
    """源码下载：zip 现场加工成带一键运行脚本的版本。

    - 上传了 source_file：重新打包（加启动器）后以附件返回；
    - 只填了 source_url：302 到外部地址；
    - 都没有：回详情页。
    """
    game = get_object_or_404(Game.objects.published(), slug=slug)

    if game.source_file:
        try:
            payload = build_runnable_zip(game.source_file, game.title)
        except SourceTooLarge:
            # 包太大/不是 zip，退回原文件，别让用户下不了
            Game.objects.filter(pk=game.pk).update(source_downloads=F("source_downloads") + 1)
            return redirect(game.source_file.url)
        except OSError:
            return redirect(game.get_absolute_url())

        Game.objects.filter(pk=game.pk).update(source_downloads=F("source_downloads") + 1)
        return FileResponse(
            payload,
            as_attachment=True,
            filename=f"{game.slug}-源码.zip",
            content_type="application/zip",
        )

    if game.source_url:
        Game.objects.filter(pk=game.pk).update(source_downloads=F("source_downloads") + 1)
        return redirect(game.source_url)

    return redirect(game.get_absolute_url())


@require_GET
def random_game(request: HttpRequest) -> HttpResponse:
    """「随便玩一个」：随机跳转到一款已发布游戏。"""
    ids = list(Game.objects.published().values_list("id", flat=True))
    if not ids:
        return redirect("games:index")
    return redirect(Game.objects.get(pk=random.choice(ids)).get_absolute_url())


@require_GET
def healthz(request: HttpRequest) -> JsonResponse:
    """部署自检接口，方便老师确认服务是否活着。"""
    return JsonResponse({"status": "ok", "games": Game.objects.published().count()})


def help_page(request: HttpRequest) -> HttpResponse:
    """写给老师和同学的上架说明页。"""
    return render(request, "games/help.html", {"page_title": "上架说明"})


# --------------------------------------------------------------------------
# 投稿
# --------------------------------------------------------------------------
@require_http_methods(["GET", "POST"])
def submit(request: HttpRequest) -> HttpResponse:
    """同学提交作品：上传压缩包 → 待老师审核。"""
    if request.method == "POST":
        form = SubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            ip = _client_ip(request)
            if _recent_submission_count(ip) >= MAX_SUBMISSIONS_PER_HOUR:
                form.add_error(
                    None,
                    f"提交太频繁了：每小时最多 {MAX_SUBMISSIONS_PER_HOUR} 个，请稍后再来。",
                )
            else:
                submission = form.save(commit=False)
                submission.submitter_ip = ip
                submission.save()
                return redirect("games:submit_done", pk=submission.pk)
    else:
        form = SubmissionForm()

    return render(request, "games/submit.html", {
        "form": form,
        "max_mb": MAX_ARCHIVE_MB,
        "categories": Category.objects.order_by("order", "id"),
        "page_title": "提交游戏",
    })


@require_GET
def submit_done(request: HttpRequest, pk: int) -> HttpResponse:
    submission = get_object_or_404(Submission, pk=pk)
    return render(request, "games/submit_done.html", {
        "submission": submission,
        "page_title": "提交成功",
    })


def _client_ip(request: HttpRequest) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR") or ""


def _recent_submission_count(ip: str) -> int:
    if not ip:
        return 0
    since = timezone.now() - timedelta(hours=1)
    return Submission.objects.filter(submitter_ip=ip, created_at__gte=since).count()


def _wants_json(request: HttpRequest) -> bool:
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return True
    if request.headers.get("accept", "").startswith("application/json"):
        return True
    return False


def page_not_found(request: HttpRequest, exception: Exception) -> HttpResponse:
    return render(request, "404.html", status=404)


def server_error(request: HttpRequest) -> HttpResponse:
    return render(request, "500.html", status=500)
