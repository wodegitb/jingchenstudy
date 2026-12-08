# 01 · 任务一：Nginx 安装与静态站点

> 目标拆解：① 用包管理器装 nginx 并开机自启 ② 找到主配置/站点配置/访问日志/错误日志/默认站点目录 ③ 写 HTML 配成站点 ④ 配第二个站点用不同域名访问 ⑤ 每次改完先 `nginx -t` 再生效
> 交付物：两个站点配置文件、一份学习笔记
> 预计时间：3–4 小时

---

## 1.1 先看装没装，再决定怎么装

**做什么**：动手前先确认系统里有没有 nginx，避免跟已有服务打架。

**敲什么**：

```bash
which nginx
nginx -v
ss -lntp | grep -E ':(80|8080|8090)\b'
dpkg -l | grep -i nginx
```

**为什么**：
- `which nginx` 有输出说明已经装了，可能是镜像预装的，或者是别的软件依赖带进来的。
- `ss -lntp` 看端口有没有被占。**如果 8080 已经被占用，后面 nginx 起不来会报 `bind() failed (98: Address already in use)`**，提前发现省得排查。
- `dpkg -l` 是 Debian/Ubuntu 查"装了哪些软件包"的命令。

**验证**：`which nginx` 没输出（什么都不打印）= 没装，往下走。如果有输出，并且 `ss` 里能看到 nginx 占着 80，那你得先决定是保留还是卸载：

```bash
# 只有确认是多余装的时候才执行，会停服务并卸载
systemctl stop nginx
apt remove -y --purge nginx nginx-common nginx-core
```

---

## 1.2 用 apt 安装 nginx

**做什么**：从 Ubuntu 官方源装 nginx，装完后系统会自动帮你启动并设置开机自启。

**敲什么**：

```bash
apt update
apt install -y nginx
```

**为什么**：

- `apt update` **不是升级软件**，而是刷新"软件清单"（`/var/lib/apt/lists/`）。清单过期，`apt install` 会报"找不到包"或下载到旧版本。**新机器第一件事就是 apt update**。
- `apt install nginx` 装的是 Ubuntu 官方打包的 nginx（22.04 上是 **1.18.0** 版本，Debian 打包，比官方最新版落后，但功能齐全、配置规范、有安全更新，学习用它最省事）。官方原生包和官方 apt 源装的是同一个东西，只是打包方式不同。
- `-y` 是自动确认，不用手动按 y。

**安装过程会看到什么**：apt 装完后会自动执行 `systemctl start nginx` 和一些 systemd 配置，屏幕上会闪过一行 `Created symlink ... nginx.service`，这就是"开机自启"的软链被创建了。

**验证**：

```bash
nginx -v
systemctl status nginx --no-pager
```

预期：
- `nginx version: nginx/1.18.0 (Ubuntu)` 之类
- status 显示 `Active: active (running)`，下面还有一行 `Loaded: loaded (/lib/systemd/system/nginx.service; enabled; ...)`，**`enabled` 就表示开机自启已开启**

---

## 1.3 显式确认开机自启 + 启动

**做什么**：哪怕安装时自动做了，也要手动再确认一遍，养成"我说了算"的习惯。

**敲什么**：

```bash
systemctl enable nginx      # 设置开机自启
systemctl start nginx       # 启动（已经在跑的话这句无害）
systemctl is-enabled nginx  # 检查是否开机自启
systemctl is-active nginx   # 检查是否正在运行
```

**为什么**：
- `enable` 做的事：在 `/etc/systemd/system/multi-user.target.wants/` 下创建一个指向 `/lib/systemd/system/nginx.service` 的软链接。开机时 systemd 遍历这个目录，看到链接就启动对应服务。
- `is-enabled` 输出 `enabled` 就是成功了。如果输出 `disabled`，说明软链没建上。
- **`systemctl` 管理的是"服务"，`nginx -s` 管理的是"nginx 进程"**，两者不能混：`systemctl reload nginx` 等价于 `nginx -s reload`，但 `systemctl` 会做额外检查（服务是否活着、pid 文件对不对），所以**推荐用 systemctl**。

**验证**：

```bash
systemctl is-enabled nginx   # 期望：enabled
systemctl is-active nginx    # 期望：active
curl -I http://127.0.0.1     # 期望：HTTP/1.1 200 OK
```

最后一条是在**服务器本机**访问默认站点，走的是 Ubuntu 自带的 `/etc/nginx/sites-available/default`，它把 `http://127.0.0.1` 映射到 `/var/www/html`。看到 200 说明 nginx 已经在干活了。

---

## 1.4 找到那五样东西（任务书第 2 条）

**做什么**：把主配置、站点配置目录、访问日志、错误日志、默认站点目录全部定位出来，并理解它们为什么在那儿。

### 用包管理器反查所有文件路径（万能方法）

**敲什么**：

```bash
dpkg -L nginx | grep -E '\.conf$|/bin/|/sbin/'
dpkg -L nginx-common | grep -E '\.conf$'
```

**为什么**：`dpkg -L 包名` 列出这个包安装的**每一个文件**。这是"我不知道某软件的文件在哪"的通用解法，比全网搜资料靠谱。nginx 在 Ubuntu 上被拆成三个包：
- `nginx`：主程序
- `nginx-common`：公共配置文件、日志轮转脚本
- `nginx-core`：核心模块

### 用 nginx 自报家门

**敲什么**：

```bash
nginx -V 2>&1 | tr ' ' '\n' | grep -E 'conf-path|prefix|log'
```

**为什么**：`nginx -V`（大写 V）打印编译参数，里面 `--conf-path=` 就是主配置路径，`--prefix=` 是安装前缀，`--http-log-path` / `--error-log-path` 是日志默认路径。**这是 nginx 自己说的，最权威**。

预期输出里能看到：

```
--prefix=/usr/share/nginx
--conf-path=/etc/nginx/nginx.conf
--http-log-path=/var/log/nginx/access.log
--error-log-path=/var/log/nginx/error.log
--modules-path=/usr/lib/nginx/modules
```

### 五样东西的最终答案

| 你要找的 | 路径 | 说明 |
|---|---|---|
| **主配置文件** | `/etc/nginx/nginx.conf` | 全局入口，`http{}` 层配置在这里 |
| **站点配置目录** | `/etc/nginx/sites-available/`（存草稿）<br>`/etc/nginx/sites-enabled/`（**真正生效的**）<br>`/etc/nginx/conf.d/`（全局片段，也生效） | 见下面 1.5 详解 |
| **访问日志** | `/var/log/nginx/access.log` | 每来一个请求记一行 |
| **错误日志** | `/var/log/nginx/error.log` | nginx 自身的报错、后端连不上、权限问题等 |
| **默认站点目录** | `/var/www/html` | Ubuntu 默认站点 `default` 的 `root` 指向这里 |
| nginx 程序 | `/usr/sbin/nginx` | |
| PID 文件 | `/run/nginx.pid` | master 进程号，`nginx -s reload` 靠它找进程 |
| 模块目录 | `/usr/lib/nginx/modules/` | 动态模块（如 `ngx_http_geoip_module`） |

**验证**：

```bash
ls -l /etc/nginx/
ls -l /var/log/nginx/
ls -l /var/www/html/
```

**为什么这些路径是这样**：Linux 有 FHS（文件系统层级标准）：`/etc` 放配置，`/var/log` 放日志，`/var/www` 是 Debian 系的 Web 内容惯例目录（RHEL 系习惯用 `/usr/share/nginx/html`）。**记住这个约定，换一台机器也能猜个八九不离十**。

---

## 1.5 搞懂 sites-available 和 sites-enabled 的关系（重点，别绕晕）

**做什么**：理解为什么会有两个"站点目录"，而不是直接改 nginx.conf。

**敲什么**：

```bash
ls -l /etc/nginx/sites-available/
ls -l /etc/nginx/sites-enabled/
cat /etc/nginx/nginx.conf | grep -n include
```

预期你会看到 `sites-enabled/` 里的 `default` 是一个**箭头**（软链接）：

```
lrwxrwxrwx 1 root root 34 ... default -> /etc/nginx/sites-available/default
```

**为什么这么设计**：

```
/etc/nginx/
├── nginx.conf                  ← 主配置，里面有 include 语句
├── sites-available/            ← "仓库"：所有站点配置的完整文件都放这
│   ├── default
│   ├── site1.conf              ← 你写的
│   └── site2.conf
├── sites-enabled/              ← "开关"：只有这里的文件会被加载
│   ├── default -> ../sites-available/default    ← 软链
│   └── site1.conf -> ../sites-available/site1.conf
└── conf.d/                     ← 全局片段目录，里面的 *.conf 也会被加载
```

`nginx.conf` 的 `http{}` 里有：

```nginx
include /etc/nginx/conf.d/*.conf;
include /etc/nginx/sites-enabled/*;
```

**这两行是"加载开关"**：
- `include /etc/nginx/sites-enabled/*` 会读取该目录下**所有文件**（包括软链指向的真实文件）
- `sites-available/` 里的文件**没被软链过来，就不会被加载**
- 所以"启用一个站点" = 在 `sites-enabled/` 建一个指向 `sites-available/` 的软链
- "禁用一个站点" = 删掉那个软链（`rm`），**不要删原文件**

**为什么要这么麻烦**：想象你管理 30 个站点，想临时下线一个。如果所有配置都写在一个 `nginx.conf` 里，你得注释掉一大段再恢复，容易改错。用软链，`rm` 一下就下线，`ln -s` 一下就上线，**原文件始终完好**。这是 Debian/Ubuntu 的打包规范，RHEL 系没有这个约定（它只有一个 `conf.d/`），但原理一样。

**验证**：`readlink /etc/nginx/sites-enabled/default` 输出 `/etc/nginx/sites-available/default`。

---

## 1.6 读懂 nginx.conf 的层级结构（笔记要抄这段）

**做什么**：把 `nginx.conf` 从头看一遍，画出层级图。这是任务书要求的"学习笔记"核心内容。

**敲什么**：

```bash
cat -n /etc/nginx/nginx.conf
```

**完整结构（Ubuntu 22.04 默认版，我加了逐行注释）**：

```nginx
user www-data;                       # ① 工作进程用什么用户跑（决定它能读哪些文件）
worker_processes auto;               # ① 工作进程数，auto = CPU 核数
pid /run/nginx.pid;                  # ① master 进程 PID 文件
include /etc/nginx/modules-enabled/*.conf;   # ① 动态模块加载

events {                             # ② 连接处理层
    worker_connections 768;          # 每个 worker 最多同时 768 个连接
    # multi_accept on;               # 一次 accept 多个新连接（高并发时开）
}

http {                               # ③ HTTP 服务层（所有网站共享的配置）
    sendfile on;                     # 零拷贝发文件，静态站点性能关键
    tcp_nopush on;                   # 配合 sendfile，攒够一个包再发
    types_hash_max_size 2048;
    include /etc/nginx/mime.types;   # 扩展名 → Content-Type 的映射表
    default_type application/octet-stream;   # 认不出的类型默认值

    ssl_protocols TLSv1 TLSv1.1 TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    access_log /var/log/nginx/access.log;    # ④ 全局访问日志（server 里可覆盖）
    error_log  /var/log/nginx/error.log;     # ④ 全局错误日志

    gzip on;                         # 压缩响应体，省带宽

    include /etc/nginx/conf.d/*.conf;        # 加载 conf.d 片段
    include /etc/nginx/sites-enabled/*;      # 加载启用的站点（← 你的站点从这里进来）
}
```

### 四个层级分别管什么（这是笔记的核心）

| 层级 | 管什么 | 典型指令 | 一句话理解 |
|---|---|---|---|
| **main（全局）** | 进程本身怎么跑 | `user` `worker_processes` `pid` `error_log` | "nginx 这个进程用什么身份、开几个" |
| **events** | 网络连接怎么处理 | `worker_connections` `use epoll` `multi_accept` | "一个进程最多能同时抓多少连接" |
| **http** | 所有 HTTP 服务的公共规则 | `include` `log_format` `gzip` `keepalive_timeout` `mime.types` | "所有网站的公共设置 + 把站点文件引进来" |
| **server** | **一个虚拟主机**（一个端口 + 一组域名） | `listen` `server_name` `root` `access_log` | "一个网站的身份：听哪个端口、认哪个域名" |
| **location** | **一个 URI 路径**怎么处理 | `return` `proxy_pass` `try_files` `alias` | "这个路径的请求交给谁处理" |

**包含关系**：

```
main（全局）
├── events{}
└── http{}
    ├── （http 层的公共指令）
    ├── server{}          ← 站点 A
    │   ├── location / {}
    │   ├── location /api/ {}
    │   └── location = /favicon.ico {}
    └── server{}          ← 站点 B
        └── location / {}
```

**配置继承规则（很重要）**：

> **子块没写的指令，自动继承父块的；子块写了，就覆盖父块的。**

举例：`http{}` 里写了 `access_log /var/log/nginx/access.log`，某个 `server{}` 里又写了 `access_log /var/log/nginx/site1.log`，那这个 server 的请求就记到 `site1.log`，其他 server 还是记到全局的。**location 里再写一次，就再往下覆盖**。

这条规则解释了为什么你只写了几行 `server{}` 就"自动"有了访问日志——它是从 `http{}` 继承下来的。

**验证**：用自己的话把上表默写一遍。这是面试必问："nginx.conf 里 http、server、location 分别是什么？"

---

## 1.7 写第一个 HTML 页面

**做什么**：在 `/var/www/site1/` 里放一个自己写的 `index.html`。

**敲什么**：

```bash
mkdir -p /var/www/site1

cat > /var/www/site1/index.html <<'EOF'
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>站点一 · 精臣学习用</title>
  <style>
    body { font-family: system-ui, sans-serif; background:#0f172a; color:#e2e8f0;
           display:flex; align-items:center; justify-content:center; height:100vh; margin:0; }
    .card { text-align:center; padding:40px 60px; border:1px solid #334155; border-radius:16px;
            background:#1e293b; }
    h1 { margin:0 0 12px; font-size:32px; }
    p  { margin:6px 0; color:#94a3b8; }
    code { background:#0f172a; padding:2px 6px; border-radius:4px; color:#38bdf8; }
  </style>
</head>
<body>
  <div class="card">
    <h1>这是站点一</h1>
    <p>域名：<code>site1.test</code> · 端口：<code>8080</code></p>
    <p>文件位置：<code>/var/www/site1/index.html</code></p>
    <p>看到这行说明 nginx 静态站点配通了。</p>
  </div>
</body>
</html>
EOF

ls -l /var/www/site1/
```

**为什么**：

- `mkdir -p` 的 `-p` 是"父目录不存在就一起建，已存在不报错"。写脚本时必备。
- 用的是 `cat > 文件 <<'EOF' ... EOF` 这种 heredoc 写法：`<<'EOF'` 里的内容**原样写进文件**，单引号包住 `EOF` 表示**不做变量替换**（如果不加引号，`$` 开头的会被 shell 展开，HTML 里写了 `$` 就出事）。这是"在服务器上写多行文件"最稳的方式，比 vim 好学，比一行行 echo 省事。
- **为什么目录是 `/var/www/site1` 而不是 `/var/www/html`**：`/var/www/html` 是默认站点的目录，你再去改它，等于在改别人的地盘。**新建一个目录，和默认站点完全隔离**，出了问题也能确定是自己的配置。生产上每个站点一个独立目录，是标准做法。
- **为什么"静态"**：nginx 不做任何计算，直接把文件内容原样吐给浏览器。它的核心竞争力就在这——直接读磁盘、零拷贝、几万并发轻松，所以静态资源和前端页面都敢放 nginx 上。

**验证**：

```bash
cat /var/www/site1/index.html | head -5
ls -ld /var/www/site1 /var/www/site1/index.html
```

权限应该是 `drwxr-xr-x`（755）。如果目录权限被改成了 700，nginx 的 `www-data` 用户读不了，就会 **403**。这是后面常见错误之一。

---

## 1.8 写站点一的配置并启用

**做什么**：写 `site1.conf`，建成软链，检查语法，reload，然后访问。

**先关掉默认站点（关键）**：

```bash
ls -l /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
```

**为什么必须关**：Ubuntu 默认的 `default` 站点写的是：

```nginx
server {
    listen 80 default_server;
    server_name localhost;
    root /var/www/html;
    ...
}
```

它占了 `default_server`。**当请求的 Host 匹配不上任何站点的 `server_name` 时，nginx 会把请求交给 `default_server`**。我们现在用 8080 端口，端口不同不冲突，但养成习惯：**自己的站点接管之前，先禁掉模板站点**，否则你会看到"我配的站点怎么不生效"，实际是被 default 接走了。

**写配置**：

```bash
cat > /etc/nginx/sites-available/site1.conf <<'EOF'
# ============================================================
# 站点一：site1.test  端口 8080
# 文件位置：/etc/nginx/sites-available/site1.conf
# 启用方式：ln -s 到 sites-enabled/
# ============================================================
server {
    listen 8080 default_server;      # 监听 8080，本端口没匹配上域名时的兜底
    server_name site1.test;          # 认这个域名（靠 Host 头判断）

    root /var/www/site1;             # 站点文件根目录
    index index.html;                # 目录默认首页

    access_log /var/log/nginx/site1.access.log;   # 本站独享访问日志
    error_log  /var/log/nginx/site1.error.log;    # 本站独享错误日志

    location / {
        try_files $uri $uri/ =404;   # 找文件，找不到就 404
    }
}
EOF
```

**逐行解释**（笔记可以抄这段）：

| 指令 | 作用 |
|---|---|
| `server { }` | 一个虚拟主机，等于"一个网站" |
| `listen 8080` | 监听 8080 端口，接受外网请求 |
| `listen ... default_server` | 同端口上多个 server 时，Host 匹配不上的请求给这个。**一个端口只能有一个 default_server** |
| `server_name site1.test` | 域名白名单。浏览器发来的 `Host: site1.test` 匹配上就用这个 server |
| `root /var/www/site1` | 请求的 URI 拼在这个目录后面去找文件。`GET /a.html` → `/var/www/site1/a.html` |
| `index index.html` | 请求的是目录（如 `/`）时，去目录里找 `index.html` 顶上 |
| `access_log ...` | 这个 server 的访问日志写到哪（不写就继承 http 层的） |
| `try_files $uri $uri/ =404` | 依次尝试：① 原 URI 当文件 ② 当目录 ③ 都没有就返回 404。**比不写更安全**，不写的话 nginx 也会处理，但写了之后行为明确、可控 |

**为什么 `default_server` 给 site1 而不是 site2**：两个站点共用 8080 端口时，必须有且只有一个"兜底"。site1 是我最早的站点，让它兜底，方便验证"访问 IP:8080 会落到哪儿"。

**为什么要给每个站点单独的日志文件**：调试时同时开了两个站点，如果日志混在一起，你分不清是哪个站点出的错。**每个站点独立日志，是排查问题的第一把钥匙**。

**启用 + 检查 + 生效**：

```bash
ln -s /etc/nginx/sites-available/site1.conf /etc/nginx/sites-enabled/site1.conf

nginx -t
systemctl reload nginx
```

**`ln -s` 的坑**：如果目标链接已存在，会报 `File exists`。先 `rm -f` 再建，或者用 `ln -sf`。
**`nginx -t` 的输出要能背下来**：

```
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

两行都出现才算过。**只有第一行、没有第二行 = 配置能解析但有语义问题**（比如端口冲突、日志目录不存在）。报错会带你到"文件:行号"，照着改。

**验证**：

```bash
nginx -T | grep -A2 "server_name site1.test"     # 确认配置真的被加载了
ss -lntp | grep 8080                              # 确认端口在监听
curl -I http://127.0.0.1:8080                     # 期望 200
curl -s http://127.0.0.1:8080 | grep 站点一        # 期望打印出标题那行
```

`nginx -T` 是"排查配置不生效"的神器：它会打印 **nginx 实际加载的完整配置（include 全部展开）**。你在 `nginx -T` 里搜不到自己的配置，就说明文件没被 include 进去（多半是没建软链、放错目录、文件名不以 `.conf` 结尾之类）。

**刷新浏览器**（本机）：

```
http://你的公网IP:8080
```

看到深色卡片写"这是站点一"，说明全通了。

如果**浏览器打不开但 curl 本机 200**：99% 是安全组没放行（回 0.3 检查），或者本机网络拦截。千万别在这时候怀疑 nginx。

---

## 1.9 配置第二个站点（懂虚拟主机，也懂 hosts）

任务书给了两个方案："不同端口"或"不同域名（改本机 hosts）"。**两个我都带你做，因为它们是两个不同的知识点**。

### 方案 A（推荐先做）：同端口 + 不同域名 → 这才是"虚拟主机"

**做什么**：site2 也用 8080，靠 `server_name` 区分。

```bash
mkdir -p /var/www/site2

cat > /var/www/site2/index.html <<'EOF'
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>站点二 · 精臣学习用</title>
  <style>
    body { font-family: system-ui, sans-serif; background:#102a2a; color:#e0f2f1;
           display:flex; align-items:center; justify-content:center; height:100vh; margin:0; }
    .card { text-align:center; padding:40px 60px; border:1px solid #2f5d5d; border-radius:16px;
            background:#163b3b; }
    h1 { margin:0 0 12px; font-size:32px; color:#7fffd4; }
    p  { margin:6px 0; color:#99c7c2; }
    code { background:#0d2424; padding:2px 6px; border-radius:4px; color:#4dd0e1; }
  </style>
</head>
<body>
  <div class="card">
    <h1>这是站点二</h1>
    <p>域名：<code>site2.test</code> · 端口：<code>8080</code></p>
    <p>文件位置：<code>/var/www/site2/index.html</code></p>
    <p>和站点一共用 8080，靠 Host 头区分 —— 这就是虚拟主机。</p>
  </div>
</body>
</html>
EOF
```

```bash
cat > /etc/nginx/sites-available/site2.conf <<'EOF'
# ============================================================
# 站点二：site2.test  端口 8080（与站点一同端口，靠域名区分）
# ============================================================
server {
    listen 8080;                     # 注意：没有 default_server，它不当兜底
    server_name site2.test;          # 只认这个域名

    root /var/www/site2;
    index index.html;

    access_log /var/log/nginx/site2.access.log;
    error_log  /var/log/nginx/site2.error.log;

    location / {
        try_files $uri $uri/ =404;
    }
}
EOF

ln -s /etc/nginx/sites-available/site2.conf /etc/nginx/sites-enabled/site2.conf
nginx -t && systemctl reload nginx
```

**为什么这么写就实现了"一台机器跑两个网站"**：

HTTP 请求里有个 `Host` 头，写着"我要访问哪个域名"。nginx 收到请求后：

1. 先按 **`listen` 端口** 找到候选 server（8080 上有 site1、site2 两个）
2. 再按 **`Host` 头** 去匹配候选 server 的 `server_name`
3. 匹配上就用那个 server 的配置处理；**一个都匹配不上，交给 `default_server`**

所以：

| 你访问 | 请求的 Host | 命中哪个 |
|---|---|---|
| `http://IP:8080` | IP（匹配不上任何 server_name） | site1（它是 default_server） |
| `http://site1.test:8080` | `site1.test` | site1 |
| `http://site2.test:8080` | `site2.test` | site2 |

**这就是"虚拟主机"（Virtual Host）的本质：一个端口 + 一个 nginx 进程，同时服务多个域名。** 你省了端口、省了进程、省了内存。生产上主流做法就是这样。

### 验证 hosts 方案

本机 PowerShell：

```powershell
curl.exe -I http://site1.test:8080
curl.exe -I http://site2.test:8080
```

浏览器打开：

```
http://site1.test:8080    → 深蓝卡片
http://site2.test:8080    → 深绿卡片
http://你的IP:8080        → 深蓝卡片（兜底给了 site1）
```

**如果 hosts 没生效**：浏览器会显示"无法访问此网站"。排查顺序：
1. `ping site1.test` 看解析 IP 对不对
2. `ipconfig /flushdns` 再试
3. 用 `curl.exe -v http://site1.test:8080` 看卡在哪一步（DNS 还是连接）

**不配 hosts 也能验证**，用 curl 手动带 Host 头：

```bash
# 在服务器上执行
curl -s -H "Host: site2.test" http://127.0.0.1:8080 | grep 站点二
```

**为什么这条能验证**：`curl -H "Host: ..."` 就是伪造浏览器发来的 Host 头。nginx 只看 Host 头，不看真实来源。这条命令证明了"域名区分"完全靠 Host，跟 DNS 无关。

### 方案 B（可选）：不同端口

如果不想改 hosts，就把 site2 的 `listen` 改成 8081：

```bash
sed -i 's/listen 8080;/listen 8081;/' /etc/nginx/sites-available/site2.conf
nginx -t && systemctl reload nginx
```

然后**安全组记得放行 8081**（在 8080/8099 那一段里的话已经覆盖了）。

访问 `http://IP:8081` 看站点二。

**两个方案的差别（面试可能问）**：

| | 同端口 + 不同域名 | 不同端口 |
|---|---|---|
| 用户体验 | 域名不同，看起来像两个独立网站 | 端口不同，一看就是一个服务器的两个服务 |
| 需要域名 | 需要（或至少 hosts） | 不需要，IP+端口就行 |
| 扩展性 | 加站点只要加 server 块 | 每个站点要占一个端口，端口有限 |
| 生产常见度 | 主流 | 少（多用于内部服务/测试） |

**选方案 A 作为最终交付**，方案 B 只做了解。

---

## 1.10 整理交付物

任务书要"两个站点的配置文件"。你的文件已经在服务器上了，**再备份一份到自己电脑**：

```bash
# 服务器上：把配置和页面打包
mkdir -p /root/nginx-lab-output
cp /etc/nginx/sites-available/site1.conf /root/nginx-lab-output/
cp /etc/nginx/sites-available/site2.conf /root/nginx-lab-output/
cp /etc/nginx/nginx.conf /root/nginx-lab-output/nginx.conf.orig
tree /root/nginx-lab-output
```

本机 PowerShell 下载：

```powershell
scp root@你的公网IP:/root/nginx-lab-output/*.conf "D:\study\精臣学习\学习指南\"
```

> 这里的 `*` 是 scp 通配，会把三个文件都拉下来。本地 `configs/` 目录里已经有一份内容一致的成品，你可以直接对比。

**交付物清单（你自己再核对一遍）**：

- [ ] `site1.conf`（站点一，8080，default_server，域名 site1.test）
- [ ] `site2.conf`（站点二，8080，域名 site2.test）
- [ ] `index.html` 两份（内容不同）
- [ ] 学习笔记（见下一节模板）

---

## 1.11 学习笔记模板（直接填）

任务书要求笔记包含三块内容，我给你一个骨架，你把 {} 里的填掉：

```markdown
# Nginx 学习笔记 · 任务一

## 一、关键文件路径
| 项目 | 路径 | 我是怎么找到的 |
|---|---|---|
| 主配置文件 | /etc/nginx/nginx.conf | nginx -V 的 --conf-path |
| 站点配置目录 | /etc/nginx/sites-available + sites-enabled | {你怎么发现的} |
| 访问日志 | /var/log/nginx/access.log | |
| 错误日志 | /var/log/nginx/error.log | |
| 默认站点目录 | /var/www/html | |
| nginx 程序 | /usr/sbin/nginx | which nginx |
| PID 文件 | /run/nginx.pid | |

## 二、nginx.conf 的层级结构
（把 1.6 的表抄一遍，用你自己的话写每个层级"管什么"）
- main：
- events：
- http：
- server：
- location：
- 继承规则：

## 三、遇到的问题和解决办法
| 现象 | 原因 | 解决 |
|---|---|---|
| {例：浏览器打不开，curl 本机 200} | {安全组没放行} | {加规则} |
| {例：改了配置没反应} | {没建软链/没 reload} | {} |
| {你自己的} | | |

## 四、一句话总结
"装 nginx 不只是 apt install，关键是想清楚：配置文件在哪、改完怎么生效、
生效了怎么验证。这三件事贯通了，后面 location、proxy、upstream 都是同一个套路。"
```

---

## 1.12 验收问题：先自己答，再看答案

**Q1：`nginx -t` 和 `nginx -s reload` 各自是做什么的？**

<details>
<summary>点开看答案</summary>

**`nginx -t`（test）**：只**检查配置文件的语法**，不加载、不生效、不影响正在运行的进程。它会：
- 读主配置和所有 include 的文件
- 检查语法错误、指令是否存在、上下文是否合法
- 检查日志文件能否打开、端口有没有冲突这类"语义问题"
- 成功输出 `syntax is ok` + `test is successful` 两行；失败给 `文件:行号` 和原因

**`nginx -s reload`**：向 master 进程发 **HUP 信号**，让它**重新读取配置并平滑切换**：
1. master 读新配置、校验
2. master 启动新的 worker 进程（用新配置）
3. 给旧 worker 发"优雅退出"指令：**不再接新连接，但手上正在处理的请求做完再退出**
4. 旧 worker 处理完就死掉

整个过程**服务不中断，已有连接不断**。等价于 `systemctl reload nginx`。

**两者的关系**：`-t` 是"考试"，`reload` 是"上岗"。**先考试再上岗**，因为语法错了 reload 会失败（master 发现新配置不合法，保留旧配置继续跑，日志里报错）。

</details>

**Q2：`reload` 和 `restart` 有什么区别？**

<details>
<summary>点开看答案</summary>

| | reload（热加载） | restart（重启） |
|---|---|---|
| 做什么 | 向 master 发 HUP，只换 worker 进程 | stop 整个服务 + start 整个服务 |
| 服务中断 | **不断**，旧连接由旧 worker 处理完 | **会断**，几百毫秒到几秒全断 |
| 已有连接 | 保留，优雅结束 | 直接被杀掉 |
| 内存状态 | 保留（缓存、连接池还在） | 全部清空 |
| 什么时候用 | **改配置后（99% 的情况）** | 升级二进制、改了 `user`/`pid` 这类主进程级参数、reload 失败 |

**记住这句话**：**改配置永远先 `reload`，不要 `restart`**。生产环境重启一次，可能几十个用户掉线，运维大忌。

**补充**：`worker_processes`、`listen` 端口这些其实 reload 也能生效（master 会重新 fork worker、重新 bind）。真正必须 restart 的是：
- 换 nginx 二进制（升级版本）
- 改 `pid` 路径、`user`（有些场景）
- reload 报错且排不掉

</details>

---

## 1.13 本章常见报错对照表

| 报错/现象 | 原因 | 解决 |
|---|---|---|
| `bind() to 0.0.0.0:8080 failed (98: Address already in use)` | 端口被别的进程占了 | `ss -lntp \| grep 8080` 找到进程，杀掉或换端口 |
| `nginx: [emerg] unknown directive "xxx"` | 指令拼错，或者写在了不允许的层级（如 `return` 写在 http 里） | 按报错行号改，注意 `{ }` 有没有配对 |
| `nginx: [emerg] invalid number of arguments in "root"` | 指令参数数量不对（漏了分号、多写了词） | 补分号 |
| `nginx: [emerg] open() "/var/log/nginx/xxx.log" failed (13: Permission denied)` | 日志文件属主不对（比如你用普通用户建的） | `chown www-data:www-data` 或 `chmod 644` |
| 配置改了但页面没变 | ① 没建软链 ② 文件不在 include 范围 ③ 没 reload ④ 浏览器缓存 | 依次查：`nginx -T \| grep 站点名`、`ls -l sites-enabled`、`systemctl reload`、Ctrl+F5 |
| 403 Forbidden | 目录/文件权限不对，`www-data` 读不了 | `ls -ld` 看权限，`chmod 755`、`chown -R www-data:www-data` |
| 404 Not Found | `root` 路径写错、`index` 文件不存在、`try_files` 找不到 | 检查 `root` 和文件名大小写（Linux 大小写敏感！） |
| 浏览器"无法访问此网站"，但服务器 curl 200 | 安全组没放行 / 本机防火墙 / hosts 配错 | 回 0.3，用 `curl -v` 看卡在哪一步 |
| `502 Bad Gateway` | 本章不会出现（本章是静态站点），出现说明你 proxy 配了但后端没起 | 见第 03 章 |

---

## 1.14 本章自检清单

做完打勾，全部打勾才进第 02 章：

- [ ] `systemctl is-enabled nginx` = `enabled`
- [ ] `systemctl is-active nginx` = `active`
- [ ] 能说出五个关键路径，不看书
- [ ] 能画出 main / events / http / server / location 的包含关系
- [ ] 能解释 `sites-available` 和 `sites-enabled` 的区别，知道"下线站点是删软链"
- [ ] `http://IP:8080` 看到站点一
- [ ] `http://site1.test:8080` 看到站点一
- [ ] `http://site2.test:8080` 看到站点二
- [ ] 会背 `nginx -t` 成功时的两行输出
- [ ] 能讲清 `reload` 和 `restart` 的区别
