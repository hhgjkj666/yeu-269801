# 部署手册

这份文档写给「负责把网站挂到服务器上」的人（通常是老师或信息中心的同学）。
两种最常见的场景都覆盖了：**Linux 云服务器** 和 **Windows 服务器 / 办公室电脑**。

---

## 0. 上线前检查清单

- [ ] `DJANGO_SECRET_KEY` 换成一串随机字符（不要用仓库里的默认值）
- [ ] `DJANGO_DEBUG=0`
- [ ] `DJANGO_ALLOWED_HOSTS` 填真实域名 / IP
- [ ] 执行过 `python manage.py collectstatic`
- [ ] 用 `createsuperuser` 建了管理员，并改掉默认弱密码
- [ ] `media/` 目录可写，且已纳入备份
- [ ] 要提供网页版游戏的话，先跑过 `scripts\fetch-web-runtime.ps1`（运行时约 33MB，不进仓库）
- [ ] 静态服务不要给 `*.tar.gz` 加 `Content-Encoding: gzip`（会把网页版游戏卡在 Loading）
- [ ] 数据库文件（默认 `db.sqlite3`）已纳入备份
- [ ] 配置了 HTTPS（公网访问时强烈建议）

站点文案通过环境变量覆盖，不需要改代码：

```powershell
$env:GAMEHUB_SITE_NAME = "XX 中学游戏馆"
$env:GAMEHUB_SITE_TAGLINE = "同学们自己做的游戏"
$env:GAMEHUB_FOOTER_NOTE = "社团活动作品，仅供学习交流"
```

---

## 1. Linux：gunicorn + Nginx

以 Ubuntu 22.04 / Debian 12 为例，假设代码放在 `/srv/gamehub`，域名为 `game.example.com`。

### 1.1 准备环境

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip nginx
sudo useradd -r -s /usr/sbin/nologin gamehub || true

cd /srv
sudo git clone <你的仓库地址> gamehub   # 或者直接上传代码压缩包
sudo chown -R gamehub:www-data /srv/gamehub

sudo -u gamehub python3 -m venv /srv/gamehub/.venv
sudo -u gamehub /srv/gamehub/.venv/bin/pip install -r /srv/gamehub/requirements.txt
sudo -u gamehub /srv/gamehub/.venv/bin/pip install gunicorn
```

### 1.2 配置环境变量

```bash
sudo tee /etc/gamehub.env > /dev/null <<'EOF'
DJANGO_SECRET_KEY=把这里换成随机字符串
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=game.example.com
DJANGO_BEHIND_PROXY=1
DJANGO_SECURE_COOKIES=1
GAMEHUB_SITE_NAME=GameHub 游戏馆
EOF
sudo chmod 600 /etc/gamehub.env
```

生成随机密钥：`python3 -c "import secrets;print(secrets.token_urlsafe(50))"`

### 1.3 初始化数据

```bash
cd /srv/gamehub
sudo -u gamehub env $(cat /etc/gamehub.env | xargs) .venv/bin/python manage.py migrate
sudo -u gamehub env $(cat /etc/gamehub.env | xargs) .venv/bin/python manage.py collectstatic --noinput
sudo -u gamehub env $(cat /etc/gamehub.env | xargs) .venv/bin/python manage.py createsuperuser
# 可选： sudo -u gamehub ... manage.py seed_demo
```

### 1.4 systemd 服务

```ini
# /etc/systemd/system/gamehub.service
[Unit]
Description=GameHub 游戏馆
After=network.target

[Service]
User=gamehub
Group=www-data
WorkingDirectory=/srv/gamehub
EnvironmentFile=/etc/gamehub.env
ExecStart=/srv/gamehub/.venv/bin/gunicorn config.wsgi:application \
    --bind 127.0.0.1:8000 \
    --workers 3 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now gamehub
sudo systemctl status gamehub
```

### 1.5 Nginx 反向代理

```nginx
# /etc/nginx/sites-available/gamehub
server {
    listen 80;
    server_name game.example.com;

    client_max_body_size 520m;   # 允许老师上传较大的 exe

    location /static/ {
        alias /srv/gamehub/staticfiles/;
        expires 7d;
        access_log off;
    }

    location /media/ {
        alias /srv/gamehub/media/;
        expires 1d;
        add_header Cache-Control "public";
        access_log off;
        # 网页版游戏的 *.tar.gz 必须是「原始字节」，不能带 Content-Encoding
        # （带了浏览器会自动解压，解出来的裸 tar 会让 pygbag 报 not a gzip file，
        #   表现就是游戏永远停在 Loading）。nginx 默认行为是对的，别在这里加 gzip 相关指令。
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 90;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/gamehub /etc/nginx/sites-enabled/gamehub
sudo nginx -t && sudo systemctl reload nginx
```

### 1.6 HTTPS

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d game.example.com
```

证书会自动续期；续期后记得让 `DJANGO_SECURE_COOKIES=1` 已经生效（上面的配置里已开启）。

---

## 2. Windows：waitress

学校内网里最常见的场景，一台常开的 Windows 电脑当服务器。

### 2.1 安装

```powershell
cd C:\gamehub
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install waitress
```

### 2.2 设置环境变量并初始化

```powershell
$env:DJANGO_SECRET_KEY = "换成随机字符串"
$env:DJANGO_DEBUG = "0"
$env:DJANGO_ALLOWED_HOSTS = "10.0.0.20,game.example.com"
$env:DJANGO_SECURE_COOKIES = "0"      # 内网 http 访问时保持 0

.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
.\.venv\Scripts\python.exe manage.py createsuperuser
```

### 2.3 启动（前台试跑）

```powershell
.\.venv\Scripts\waitress-serve.exe --listen=0.0.0.0:8000 --threads=8 config.wsgi:application
```

> 这种方式没有反向代理，`/media/`（封面、exe、网页版游戏）由 Django 自己出
> （`config/urls.py` 里的 `serve_media`，`DEBUG=0` 也生效）。
> 内网几十个人够用；如果要做公网或人数多，按第 1 节的方式在前面加 nginx。

浏览器访问 `http://服务器IP:8000/` 验证，然后 `Ctrl+C` 停掉，改用下面的常驻方式。

### 2.4 常驻运行

**方式 A：任务计划程序（不装额外软件）**

1. 任务计划程序 → 创建任务
2. 触发器：登录时 / 开机时
3. 操作：启动程序 `C:\gamehub\.venv\Scripts\waitress-serve.exe`，
   参数 `--listen=0.0.0.0:8000 --threads=8 config.wsgi:application`，
   起始于 `C:\gamehub`
4. 勾选「不管用户是否登录都要运行」需要把环境变量写进系统环境变量（`setx /M`）

**方式 B：NSSM 注册成 Windows 服务（推荐）**

```powershell
# 下载 nssm.exe 放到 C:\tools\nssm\nssm.exe
C:\tools\nssm\nssm.exe install GameHub "C:\gamehub\.venv\Scripts\waitress-serve.exe" "--listen=0.0.0.0:8000 --threads=8 config.wsgi:application"
C:\tools\nssm\nssm.exe set GameHub AppDirectory "C:\gamehub"
C:\tools\nssm\nssm.exe set GameHub AppEnvironmentExtra DJANGO_DEBUG=0 DJANGO_SECRET_KEY=xxxx DJANGO_ALLOWED_HOSTS=10.0.0.20
C:\tools\nssm\nssm.exe set GameHub Start SERVICE_AUTO_START
net start GameHub
```

**方式 C：IIS + HttpPlatformHandler**（学校已有 IIS 时）。把站点根指向项目目录，
添加 `web.config` 由 IIS 转发到 waitress 端口即可。

> 内网 http 环境下把 `DJANGO_SECURE_COOKIES` 留空或设为 0，否则管理员会登录不上。

---

## 3. 关于静态文件与上传文件

- `collectstatic` 会把 `static/` 收集到 `staticfiles/`，由 Nginx（或 waitress + WhiteNoise）负责提供；
  开发模式下 Django 自己会处理。
- `media/` 存放老师上传的封面、截图、exe，**不要**放进 `collectstatic`，也**不要**在部署时删除。
- 如果使用 CDN 或对象存储，把 `MEDIA_URL` 改成存储地址，并在 `STORAGES` 里换成
  `django-storages` 的后端即可，业务代码不用动。

目录权限（Linux）：

```bash
sudo chown -R gamehub:www-data /srv/gamehub/media
sudo chmod -R 775 /srv/gamehub/media
```

## 4. 备份与恢复

备份三样东西：**数据库**、**media 目录**、**环境变量里的密钥**。

> 老师本机的 `games/`（收件区）和 `games_exe/`（打包产物）不在服务器上，属于工作台，
> 需要另外用 `Compress-Archive` 或网盘备份，别和服务器备份混在一起。

```bash
# Linux
cd /srv/gamehub
tar czf /backup/gamehub-$(date +%F).tar.gz db.sqlite3 media
```

```powershell
# Windows
scripts\backup.ps1 -OutDir D:\backup
```

恢复时把文件放回原位即可。迁移到新服务器后跑一次 `manage.py migrate`（如果版本有更新）。

建议用系统计划任务每天自动备份一次，保留最近 14 天。

## 5. 升级

```bash
cd /srv/gamehub
sudo -u gamehub git pull
sudo -u gamehub .venv/bin/pip install -r requirements.txt
sudo -u gamehub env $(cat /etc/gamehub.env | xargs) .venv/bin/python manage.py migrate
sudo -u gamehub env $(cat /etc/gamehub.env | xargs) .venv/bin/python manage.py collectstatic --noinput
sudo systemctl restart gamehub
```

升级前先备份。

## 6. 安全清单

- 不要在生产环境用 `runserver`，也不要把 `DEBUG=1` 暴露到公网
- 后台管理员密码至少 12 位，且不要用 `admin` / `123456`
- 公网部署必须上 HTTPS；`DJANGO_BEHIND_PROXY=1` 配 Nginx 的 `X-Forwarded-Proto`
- 上传目录不要允许执行脚本（Nginx 的 `location /media/` 里可以加
  `location ~* \.(php|py|sh)$ { deny all; }`）
- 定期 `pip list --outdated` 检查 Django 安全更新，关注 <https://www.djangoproject.com/weblog/>

## 7. 排错

| 现象 | 排查方向 |
| --- | --- |
| 502 Bad Gateway | `systemctl status gamehub` 看 gunicorn 是否在跑；端口是否被占 |
| 页面没有样式 | 没跑 `collectstatic`，或 Nginx 的 `alias` 路径写错 |
| 上传 exe 报 413 | Nginx 的 `client_max_body_size` 太小 |
| 后台能进但保存报 CSRF | `ALLOWED_HOSTS` 与实际访问域名不一致，或反代没传 `X-Forwarded-Proto` |
| 下载 404 | `media/` 路径不对，或文件被手动删除了 |
| 中文变乱码 | 数据库/终端编码问题，确认使用 UTF-8；SQLite 一般不会有这个问题 |
