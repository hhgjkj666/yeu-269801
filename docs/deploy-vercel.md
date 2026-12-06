# 部署到 Vercel

这份文档只讲 Vercel 路线。内网 / 学校服务器的部署方式见 `docs/deploy.md`。

## 为什么体积能压到 500MB 以内

Vercel 的硬限制是 **单个 Python 函数包解压后 500MB**。这个站点的代码只有几 MB，
真正占体积的是游戏产物，所以做法是把大文件从函数包里摘出去：

| 内容 | 体积 | 去哪了 |
| --- | --- | --- |
| 代码（apps/config/static/templates） | ~2MB | 进函数包 |
| `media/`（wasm 包 + 封面） | 137MB | collectstatic 后走 CDN，不进函数包 |
| `games/`、`games_src/`（源码归档） | 306MB | 仓库里保留，构建时用 `excludeFiles` 排除 |
| 已删：`media/builds` exe 安装包 | 550MB | 站上 61 款全是网页版，没有 exe 入口了 |
| 已删：`media/web/**/*.tar.gz` | 86MB | pygbag 构建残留，与 `.apk` 同内容，零引用 |
| 已删：`media/sources` 源码 zip | 111MB | 「下载源码」改指 GitHub 的 `games_src/<key>` |
| 已删：`.venv-build`/`.build-web`/`.tmp-cdp` | 480MB | 构建缓存与浏览器 profile |

结果：仓库 460MB（GitHub 侧），函数包不到 10MB。

## 一、把仓库推上去

```bash
git push --force origin main
```

这次是**重写历史**（把 500MB+ 的构建缓存从那个唯一提交里摘掉）。推完 GitHub 上
仓库体积会在几分钟到几小时内回落到 460MB 左右——旧的 pack 文件要等 GitHub 自己回收。

## 二、在 Vercel 创建项目

1. 打开 <https://vercel.com/new>，选 **Import Git Repository**，选 `hhgjkj666/yeu-269801`
2. Framework Preset 会自动识别成 **Django**（Vercel 找 `manage.py`，再读 `WSGI_APPLICATION`）
3. 不用改 Build Command：Vercel 会自动跑 `python manage.py collectstatic --noinput`
4. 点 Deploy

`vercel.json` 已经配好两件事：

- `functions["config/wsgi.py"].excludeFiles` —— 把 `media/`、`games/`、`games_src/` 挡在函数包外
- `rewrites` —— `/media/*` 重写到 `/static/media/*`，因为 collectstatic 会把 `media/`
  一起收进 `public/static/`（这是让 137MB 游戏包走 CDN 而不是函数的关键）

本地已经实跑过一次 `manage.py collectstatic` 验证这条路能走通：`public/static/`
共 393 个文件 / 139MB，其中 `public/static/media/web/*.apk` 61 个（对应站上 61 款
网页版），`public/static/media/covers/` 封面齐全。`public/` 已加进 `.gitignore`，
构建时由 Vercel 现生成，不用提交。

## 三、挂数据库（必须做）

Vercel 的函数文件系统是只读的，SQLite 只能读不能写。不接数据库的话，点赞、游玩计数、
后台上架都会报 `attempt to write a readonly database`。

1. 项目页 → **Storage** → **Create Database** → 选 **Neon**（免费档够用）
2. 创建后点 **Connect**，勾上 Production / Preview / Development
3. Vercel 会自动注入 `DATABASE_URL` 环境变量，不用手填
4. 回项目 → **Settings → Environment Variables**，补这几项：

| 变量 | 值 |
| --- | --- |
| `DJANGO_SECRET_KEY` | 一串随机字符（别用默认值） |
| `DJANGO_DEBUG` | `0` |
| `DJANGO_ALLOWED_HOSTS` | `你的项目.vercel.app,.vercel.app` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://你的项目.vercel.app` |

5. **Redeploy** 一次让变量生效

## 四、初始化线上数据库

在本地把 `DATABASE_URL` 指到 Neon，跑一次迁移（表结构要建过去）：

```bash
# .env.local 里放 Neon 给的那条连接串
set DATABASE_URL=postgresql://...?sslmode=require

.venv/Scripts/python.exe manage.py migrate
.venv/Scripts/python.exe manage.py createsuperuser
```

然后把现有 61 款游戏的记录搬过去：

```bash
# 从本地 SQLite 导出，灌进 Neon
.venv/Scripts/python.exe manage.py dumpdata games --indent 2 > games.json
.venv/Scripts/python.exe manage.py loaddata games.json
```

> 注意：`dumpdata` 时如果 `DATABASE_URL` 已经指向 Neon，导出的就是空库。
> 正确顺序是「先不设 DATABASE_URL 导出 SQLite，再设了导入 Neon」。

## 五、之后的日常流程

Vercel 上**不能上传文件**（函数文件系统只读），所以后台上架、传封面、传游戏包
都要在本地做完再推：

```bash
# 本地正常用后台 / 脚本整理，然后
git add -A
git commit -m "新增 xxx 的作品"
git push
```

推完 Vercel 自动重建，2 分钟左右上线。

## 已知限制（先知道，别踩）

| 现象 | 原因 | 应对 |
| --- | --- | --- |
| 首次访问 1~3 秒才有响应 | 函数冷启动，Django 要加载 | 正常，后续请求走热实例 |
| 后台上传封面报错 | 文件系统只读 | 本地传完再 push |
| 点赞数据偶尔计数延迟 | serverless 多实例 | 计数是数据库自增，最终一致 |
| 部署日志 `Function size` 报警 | `excludeFiles` 没命中 | 检查 `vercel.json` 里的路径大小写 |
| 用 `vercel` 命令上传时报 `exceeds 100MB` / `15000 files` | CLI 上传源文件有硬限制（Hobby 100MB、15000 个文件），而我们仓库 460MB | **不要用 CLI 上传**，一律走 Git 导入（Vercel 自己 clone，不受这条限制） |
| 点「开始游戏」后一直停在 `Loading, please wait ...` | pygbag 入口页默认按域名二选一取包：非 itch 域名走 `<bundle>.tar.gz`，而该文件在瘦身时被删了（61 个 / 86MB） | 已改为统一走 `<bundle>.apk`（zip）分支，见 `scripts/patch-bundle-zip.py`；`build-web.ps1` 也会自动加这段 |
| 某个游戏一直黑屏 | 个别作品在启动时同步加载十几 MB 的 TTF 字体，wasm 里解析很慢 | 属于作品本身的素材问题，不是部署问题；换更小的字体即可 |

## 网页版游戏的包格式（重要）

pygbag 生成的入口页里有一段二选一逻辑：

```python
if platform.window.location.host.find('.itch.zone')>0:   # itch：读 .apk（zip）
    ...
else:                                                     # 其它：读 .tar.gz
    ...
```

本项目**只分发 `.apk`**，所以这段被统一改成恒走 apk 分支。原因是 `.tar.gz`
有两个坑：

1. 任何服务器/CDN 给它加上 `Content-Encoding: gzip`，浏览器会透明解压成裸 tar，
   pygbag 直接 `tarfile.ReadError`（2026-11-21 就因为这个卡了整天）
2. 它和 `.apk` 内容完全一样，双份存储白占 86MB

`.apk` 不会被加 `Content-Encoding`，`zipfile` 也不挑 MIME，稳定得多。
以后重新打包（`scripts/build-web.ps1`）会自动写入这段判断；如果手工替换了
入口页，跑一次 `python scripts/patch-bundle-zip.py` 补齐。

## 备选：不想要动态后端

如果只想展示、不要点赞和后台，可以直接 `python manage.py collectstatic` 后把
`public/` 当纯静态站部署，体积更小、打开更快，但点赞、计数、后台上架都没有了。
