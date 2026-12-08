# 02 · 任务二：location 匹配规则与日志

> 目标拆解：① 配 5 类 location（`=` / 普通前缀 / `^~` / `~` / `~*`）② 设计 10 个请求，先预测后验证 ③ 自定义 404 ④ 一条跳转规则 ⑤ 读懂访问日志每一列 ⑥ 制造错误、在错误日志里找到
> 交付物：配置文件、实验记录表、优先级总结、一行日志的逐字段解释
> 预计时间：3–4 小时

---

## 2.1 先想清楚：location 到底在解决什么问题

上一章你配了 `location / { try_files ... }`，意思是"**所有路径**都按这个规则处理"。但真实网站的路径不是同一种东西：

| 路径 | 该干什么 |
|---|---|
| `/index.html` | 返回静态文件 |
| `/api/users` | 转发给后端 Java 服务 |
| `/static/logo.png` | 返回静态文件，还要加长缓存 |
| `/old-page` | 301 跳到新地址 |
| `/admin` | 校验权限，没登录就跳登录页 |

**`location` 就是"按路径分流"的规则表**：nginx 收到请求，先看 URI，然后决定套用哪条 location 的配置。配错了，就会出现"该给后端的请求被当静态文件返回 404"这类事故。

而 nginx 的匹配规则**不是简单的"从上往下第一个匹配"**，它有精确、前缀、正则三套机制和一套优先级。这一章就是把它们拆开看。

---

## 2.2 搭一个专门的实验室站点

**做什么**：新建一个独立站点（8090 端口），专门放 location 实验，不污染第 01 章的两个站点。

**为什么单独开一个**：实验站的配置里全是 `return` 假响应，如果混在站点一里，你以后再打开站点一会一脸懵。**实验和生产分开，是标准做法**。

**建目录和页面**：

```bash
mkdir -p /var/www/lab

cat > /var/www/lab/index.html <<'EOF'
<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>location 实验室</title>
<style>
body{font-family:system-ui,sans-serif;background:#1b1b2f;color:#eaeaea;padding:40px;}
h1{color:#f9c74f;} code{background:#2b2b45;padding:2px 6px;border-radius:4px;color:#90e0ef;}
</style></head>
<body>
<h1>location 实验室首页</h1>
<p>你访问的是 <code>location /</code> 的兜底规则，命中了真实静态文件
<code>/var/www/lab/index.html</code>。</p>
</body>
</html>
EOF

cat > /var/www/lab/404.html <<'EOF'
<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>404 · 页面走丢了</title>
<style>
body{font-family:system-ui,sans-serif;background:#2d1b1b;color:#ffe8e8;
     display:flex;align-items:center;justify-content:center;height:100vh;margin:0;}
.box{text-align:center;}
h1{font-size:72px;margin:0;color:#ff6b6b;}
p{color:#e0a3a3;}
code{background:#3d2626;padding:2px 6px;border-radius:4px;color:#ffb3b3;}
</style></head>
<body>
<div class="box">
  <h1>404</h1>
  <p>这个地址不存在，但你看到的是<strong>自定义 404 页面</strong>。</p>
  <p>它由 <code>error_page 404 /404.html</code> 指定。</p>
  <p><a href="/" style="color:#ffb3b3;">回首页</a></p>
</div>
</body>
</html>
EOF

ls -l /var/www/lab/
```

**为什么 404 页要单独写一个文件而不是直接 `return 404 "文字"`**：真实项目里 404 页要有品牌、导航、搜索框，必须是一个完整 HTML。`error_page` 让 nginx 在"任何 404 发生的地方"都跳到这个页面，包括 `try_files` 失败、`proxy_pass` 后端返回 404 的情况——**统一收口，用户体验一致**。

---

## 2.3 写 5 类 location

**做什么**：把 `= / ^~ ~ ~*` 五种写法全配进一个 server。

**敲什么**：

```bash
cat > /etc/nginx/sites-available/lab.conf <<'EOF'
# ============================================================
# 任务二：location 匹配实验室  端口 8090
# 五类 location：精确 = / 普通前缀 / 优先前缀 ^~ / 正则 ~ / 正则不区分大小写 ~*
# ============================================================
server {
    listen 8090 default_server;
    server_name _;                                  # 不挑域名，任何 Host 都接

    root /var/www/lab;
    index index.html;
    default_type "text/plain; charset=utf-8";       # return 的默认 Content-Type

    access_log /var/log/nginx/lab.access.log;
    error_log  /var/log/nginx/lab.error.log;

    # ---------- 自定义 404 ----------
    error_page 404 /404.html;
    location = /404.html {
        internal;                                   # 只允许 nginx 内部跳转，外部直接访问返回 404
    }

    # ---------- ① 精确匹配 = ----------
    location = /exact {
        return 200 "[= /exact] 命中精确匹配\n";
    }

    # ---------- ② 普通前缀匹配 ----------
    location /prefix {
        return 200 "[/prefix] 命中普通前缀匹配\n";
    }

    # ---------- ③ 优先前缀匹配 ^~ ----------
    location ^~ /prefix/static {
        return 200 "[^~ /prefix/static] 命中优先前缀匹配\n";
    }

    # ---------- ④ 正则匹配 ~（区分大小写） ----------
    location ~ /prefix/.*\.php$ {
        return 200 "[~ /prefix/.*\\.php$] 命中正则匹配（区分大小写）\n";
    }

    # ---------- ⑤ 正则匹配 ~*（不区分大小写） ----------
    location ~* /PREFIX/img {
        return 200 "[~* /PREFIX/img] 命中正则匹配（忽略大小写）\n";
    }

    # ---------- 跳转规则 ----------
    location = /old {
        return 301 /new;                            # 301 永久跳转
    }
    location = /new {
        return 200 "[= /new] 这是跳转后的新地址\n";
    }

    # ---------- 兜底 ----------
    location / {
        try_files $uri $uri/ =404;
    }
}
EOF

ln -sf /etc/nginx/sites-available/lab.conf /etc/nginx/sites-enabled/lab.conf
nginx -t && systemctl reload nginx
```

**`ln -sf` 里的 `-f`**：如果软链已经存在，强制覆盖，不用先 rm。第一次建也可以直接用。

**配置语法里两个必须注意的点**：

1. **`return 200 "文本"` 里带 `"` 和 `\` 要小心**。`return` 的文本用双引号包起来时，`\` 是转义字符，所以正则里的 `\.` 在 return 文本里要写成 `\\.`。上面配置里 `[~ /prefix/.*\\.php$]` 就是这个原因——**字符串里的 `\\.` 最终显示成 `\.`**。
2. **`default_type` 带 charset**，否则中文在浏览器里可能乱码（curl 看不出来，浏览器才挑）。

**验证**：

```bash
nginx -T | grep -c "location"     # 应该 >= 8
ss -lntp | grep 8090
curl -s http://127.0.0.1:8090/exact
```

最后一条期望输出 `[= /exact] 命中精确匹配`。

---

## 2.4 先讲规则，再动手（顺序很重要）

**为什么先讲规则**：如果先跑实验再看规则，你只是在"看现象"；先有模型再验证，叫"做实验"。任务书说"预测错了没关系，把为什么错写下来"——**没有模型就没法预测，也就没法错**。

### 匹配的完整流程（背下来）

nginx 收到一个请求的 URI 后，按下面的顺序走：

```
第一步：有没有 location = /xxx 精确匹配这个 URI？
        有 → 立刻用它，结束。（不再看任何其他规则）
        没有 → 下一步

第二步：把所有"前缀类" location（普通前缀 和 ^~）跟 URI 比，
        挑出匹配的里面最长的那个（最长前缀匹配）
        这个最长前缀是 ^~ 吗？
            是 → 立刻用它，结束。（跳过所有正则）
            否 → 记住它（先不用），进入下一步

第三步：按配置文件里的书写顺序，逐个试所有正则 location（~ 和 ~*）
        第一个匹配上的 → 立刻用它，结束。
        一个都没匹配上 → 下一步

第四步：用第二步记住的那个最长前缀。
        如果没有最长前缀（连 / 都没有）→ 用 location /（如果有）。
```

### 一句话口诀

> **精确（=）最优；其次优先前缀（^~）；再次正则（~ / ~*，按书写顺序）；最后普通前缀（长度最长者胜）。**

更口语的版本：

> **`=` 一枪毙命；`^~` 一枪毙命并且封杀正则；`~` 排队按顺序第一个中奖；普通前缀比长度，但**永远输给正则**。**

### 三个最容易记错的地方（先划重点，实验会验证）

1. **正则比普通前缀优先**。哪怕普通前缀更长，只要正则匹配，就用正则。
2. **`^~` 只在"它是最长前缀"时才封杀正则**。如果还有一个更长的普通前缀匹配，`^~` 就失效了。
3. **前缀匹配没有"边界"概念**。`location /prefix` 会匹配 `/prefix`、`/prefix/abc`、`/prefixX`——只要 URI 以 `/prefix` 开头就算。

---

## 2.5 做预测表（动手前必须先填这一列）

**做什么**：把下面 10 个请求，按你理解的规则，先填"预测命中"和"预测状态码"。**用纸写，或者复制这个表到自己的笔记里填**。

| # | 请求地址（8090 端口） | 预测命中 | 预测状态码 | 实际命中 | 实际状态码 | 原因 |
|---|---|---|---|---|---|---|
| 1 | `/exact` | | | | | |
| 2 | `/exact/` | | | | | |
| 3 | `/prefix` | | | | | |
| 4 | `/prefix/static/logo.png` | | | | | |
| 5 | `/prefix/static/x.php` | | | | | |
| 6 | `/prefix/test.php` | | | | | |
| 7 | `/PREFIX/img/a.jpg` | | | | | |
| 8 | `/index.html` | | | | | |
| 9 | `/old` | | | | | |
| 10 | `/missing.html` | | | | | |

**填的时候强迫自己想三件事**：
1. 有没有 `=` 精确命中？
2. 所有前缀里，最长的是哪条？它是不是 `^~`？
3. 要检查正则吗？哪几条正则按顺序试，第一个匹配的是谁？

---

## 2.6 写个脚本批量验证

**做什么**：一条命令跑完 10 个请求，打印状态码 + 响应正文，跟预测表对照。

**敲什么**：

```bash
cat > /root/lab-test.sh <<'EOF'
#!/usr/bin/env bash
BASE="http://127.0.0.1:8090"

paths=(
  "/exact"
  "/exact/"
  "/prefix"
  "/prefix/static/logo.png"
  "/prefix/static/x.php"
  "/prefix/test.php"
  "/PREFIX/img/a.jpg"
  "/index.html"
  "/old"
  "/missing.html"
)

printf '%-30s %-8s %s\n' "请求地址" "状态码" "响应正文（前 60 字符）"
printf '%.0s-' {1..90}; echo

for p in "${paths[@]}"; do
  code=$(curl -s -o /tmp/lab_body.txt -w '%{http_code}' "$BASE$p")
  body=$(head -c 60 /tmp/lab_body.txt | tr -d '\r\n')
  printf '%-30s %-8s %s\n' "$p" "$code" "$body"
done
EOF

chmod +x /root/lab-test.sh
/root/lab-test.sh
```

**为什么用 `curl -w '%{http_code}'`**：`-o /dev/null` 把正文丢掉，`-w` 只打印状态码等变量，这样循环输出干净。`%{redirect_url}` 能拿 301 跳到哪里，后面单独演示。

**为什么用 `head -c 60`**：正文里有中文，全打印太长，截前 60 个字符足够看出命中了哪条。

**单独看 301 跳到哪**：

```bash
curl -s -i http://127.0.0.1:8090/old | head -8
```

期望看到：

```
HTTP/1.1 301 Moved Permanently
Location: /new
```

---

## 2.7 对照答案，把"为什么错"写下来

**这就是任务书说的"预测错了没关系，重点是把为什么错写进表里"。**

### 参考答案

| # | 请求 | 实际命中 | 状态码 | 原因 |
|---|---|---|---|---|
| 1 | `/exact` | `= /exact` | 200 | URI 与精确匹配的路径**完全一致**，第一优先级，直接命中 |
| 2 | `/exact/` | `location /`（兜底）→ 404 | 404 | `=` 要求**完全相等**，多一个 `/` 就不等。前缀里没有 `/exact` 开头的规则，正则不匹配，最后落到 `/`；`try_files` 找 `/var/www/lab/exact/` 不存在 → 404 → 自定义页 |
| 3 | `/prefix` | `/prefix` | 200 | 普通前缀：URI 以 `/prefix` 开头，最长前缀就是它；没有正则匹配，用它 |
| 4 | `/prefix/static/logo.png` | `^~ /prefix/static` | 200 | 前缀里最长的是 `/prefix/static`，且是 `^~` → **跳过正则**，直接用 |
| 5 | `/prefix/static/x.php` | `^~ /prefix/static` | 200 | **本题最坑**。正则 `~ /prefix/.*\.php$` 明明匹配，但最长前缀是 `^~`，**`^~` 命中后不再检查正则**，所以正则被"封杀" |
| 6 | `/prefix/test.php` | `~ /prefix/.*\.php$` | 200 | 最长前缀是 `/prefix`（**不是** `^~`，不封杀正则），于是检查正则，第一条正则就匹配 → 用它。**这就是"正则优先于普通前缀"** |
| 7 | `/PREFIX/img/a.jpg` | `~* /PREFIX/img` | 200 | 前缀 `/prefix` 大小写敏感，不匹配 `/PREFIX`，最长前缀退化到 `/`；进正则阶段，`~` 不匹配，`~*` 匹配 → 用它 |
| 8 | `/index.html` | `location /` | 200 | 无精确、无前缀命中、无正则命中，落到兜底；`try_files` 在 root 下找到 `index.html` |
| 9 | `/old` | `= /old` | 301 | 精确命中，返回 301 + `Location: /new`；浏览器会自动再去请求 `/new` |
| 10 | `/missing.html` | `location /` → 404 | 404 | 兜底，`try_files` 找不到 → 404 → `error_page` 跳到 `/404.html` |

### 两个容易翻车的细节

**细节一：`/exact/` 为什么不是精确匹配？**
`=` 是"**字符串完全相等**"，不是"前缀"。`/exact` ≠ `/exact/`。这是面试最爱考的陷阱，很多人以为"前面一样就行"。

**细节二：`/prefix/static/x.php` 为什么不是正则？**
因为规则里写着"**如果最长前缀是 `^~`，就跳过所有正则**"。这条规则的**设计目的**是：`^~` 表达的是"这个目录下的东西我要自己管，别让正则插手"。典型场景：

```nginx
location ^~ /static/ { ... }          # 静态资源目录
location ~ \.php$ { ... }             # PHP 处理器
```

`/static/upload.php` 这种"藏在静态目录里的 php"，**必须由 static 处理，不能交给 PHP 执行器**（否则可能被上传恶意脚本执行）。`^~` 就是这层保护。

**细节三：`location /prefix` 会不会匹配 `/prefixXYZ`？**
会。前缀匹配不做边界检查。这可能是个坑：`location /api` 配上 `proxy_pass`，`/apixxx` 也会被代理走。**所以配前缀时要么带尾斜杠（`/api/`），要么用 `=` 或正则约束**。这一点在第 03 章 proxy_pass 会再讲一次。

### 进阶思考题（不计入 10 条，自己想）

| 请求 | 答案 | 为什么 |
|---|---|---|
| `/prefix/img/a.jpg` | `~* /PREFIX/img` | 大小写不敏感，`/prefix/img` 也能匹配 `~*` |
| `/prefix/static` 本身（无尾斜杠） | `^~ /prefix/static` | 最长前缀就是它自己 |
| `/new` | `= /new` | 精确 |
| 直接访问 `/404.html` | 404 | `location = /404.html` 里有 `internal`，**外部访问被拒绝**，然后又触发一次 404 → 但这个 404 不会无限循环，nginx 有保护 |

---

## 2.8 跳转规则：301 还是 302

**做什么**：`/old` → `/new` 的跳转已经在配置里，现在把两种写法和区别搞清。

**写法一：`return`（推荐）**

```nginx
location = /old {
    return 301 /new;
}
```

**写法二：`rewrite`**

```nginx
rewrite ^/old-page$ /new permanent;    # permanent = 301
rewrite ^/old2$ /new redirect;         # redirect = 302
```

**两者的区别**：

| | `return` | `rewrite` |
|---|---|---|
| 能力 | 只能返回状态码/跳转 | 能用正则改 URI，更灵活 |
| 性能 | 更快（不跑正则引擎） | 略慢 |
| 用在 | 简单跳转、固定路径 | 老站改版、URL 规则批量迁移 |
| 位置 | `server` / `location` 里 | `server` / `location` / `if` 里 |

**301 和 302 的区别（面试常问）**：

| | 301 Moved Permanently | 302 Found |
|---|---|---|
| 语义 | **永久**搬走，以后别再请求老地址 | **临时**，老地址还会回来 |
| 浏览器行为 | **会缓存**跳转结果，下次直接跳，不再问服务器 | 不缓存，每次都问 |
| SEO | 权重转移给新地址 | 不转移 |
| 典型场景 | 网站改版、域名更换 | 登录后跳首页、A/B 测试 |

**踩坑提醒**：用 301 做测试很麻烦——**浏览器会把 301 缓存住**，你把配置改回来了，浏览器还在跳。调试时用 `curl` 测（curl 不缓存），或者用 Chrome 无痕窗口。**这也是为什么测试环境跳转建议先用 302，确认逻辑对了再改 301**。

**验证**：

```bash
curl -s -I http://127.0.0.1:8090/old | head -3
# HTTP/1.1 301 Moved Permanently
# Location: /new
```

---

## 2.9 读懂访问日志的每一列

**做什么**：抓一行日志，逐字段拆开。

**敲什么**：

```bash
tail -5 /var/log/nginx/lab.access.log
```

你会看到类似这样的一行（我把一行拆成可读的形式）：

```
192.168.10.21 - - [09/Dec/2026:15:02:11 +0800] "GET /prefix/static/logo.png HTTP/1.1" 200 1234 "http://site1.test:8080/" "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36"
```

**逐字段解释（笔记直接抄这个表）**：

| 位置 | 内容 | 变量名 | 含义 |
|---|---|---|---|
| ① | `192.168.10.21` | `$remote_addr` | **客户端 IP**。注意：如果前面还有一层代理/CDN，这里是代理的 IP，不是用户的真实 IP（第 03 章讲怎么拿真实 IP） |
| ② | 第一个 `-` | `$remote_user` | HTTP Basic Auth 的用户名。没开认证就是 `-` |
| ③ | 第二个 `-` | `-` | 历史遗留的 ident 字段，基本永远是 `-`，忽略即可 |
| ④ | `[09/Dec/2026:15:02:11 +0800]` | `$time_local` | 服务器**本地时间** + 时区。`+0800` = 东八区。格式是 `日/月/年:时:分:秒` |
| ⑤ | `"GET /prefix/static/logo.png HTTP/1.1"` | `$request` | **请求行**：方法 + URI（含查询串）+ 协议版本。排查时看这个能立刻知道用户请求了什么 |
| ⑥ | `200` | `$status` | **响应状态码**。2xx 成功、3xx 跳转、4xx 客户端错、5xx 服务端错 |
| ⑦ | `1234` | `$body_bytes_sent` | **响应体字节数**（不含响应头）。用来判断是不是返回了空页面、或者响应被压缩 |
| ⑧ | `"http://site1.test:8080/"` | `$http_referer` | **从哪个页面跳过来的**（上一页地址）。直接输入网址或 curl 访问就是 `-`。这是分析流量来源的依据 |
| ⑨ | `"Mozilla/5.0 ... Chrome/120..."` | `$http_user_agent` | **客户端标识**：浏览器、版本、操作系统。爬虫、脚本的 UA 一眼能看出来 |

**这一行的"格式"是哪来的**：`nginx.conf` 的 `http{}` 里默认用内置的 `combined` 格式：

```nginx
log_format combined '$remote_addr - $remote_user [$time_local] "$request" '
                    '$status $body_bytes_sent "$http_referer" '
                    '"$http_user_agent"';
```

**`log_format` 就是"日志模板"**，`$变量` 会被替换成实际值。你可以自己定义格式，加更多字段：

```nginx
log_format detail '$remote_addr - $remote_user [$time_local] "$request" '
                  '$status $body_bytes_sent "$http_referer" "$http_user_agent" '
                  'rt=$request_time urt=$upstream_response_time '
                  'up=$upstream_addr xff=$http_x_forwarded_for';
```

| 新增字段 | 含义 | 什么时候用 |
|---|---|---|
| `$request_time` | nginx 从收到请求到发完响应的**总耗时**（秒，带小数） | 找"哪个接口最慢" |
| `$upstream_response_time` | 后端处理耗时 | 判断慢在 nginx 还是在后端 |
| `$upstream_addr` | 实际转给了哪个后端 | 配合负载均衡排查 |
| `$http_x_forwarded_for` | 代理链上的真实 IP 列表 | 有 CDN/多层代理时 |

> **注意**：自定义 `log_format` 必须写在 `http{}` 里。`conf.d/*.conf` 是被 include 到 `http{}` 内的，所以可以建一个 `/etc/nginx/conf.d/log_format.conf` 放它。**不要**写进 `sites-enabled` 的文件里（那是 server 层，放 `log_format` 会报 `unknown directive`）。

---

## 2.10 故意制造一个错误，在错误日志里找到它

**做什么**：造两个常见错误——404（文件不存在）和 403（权限拒绝），然后去 `error.log` 里对应。

### 错误一：404 文件不存在

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8090/no-such-file.html
sudo tail -3 /var/log/nginx/lab.error.log
```

期望在 error.log 看到类似：

```
2026/12/09 15:10:22 [error] 12345#12345: *87 open() "/var/www/lab/no-such-file.html" failed (2: No such file or directory), client: 127.0.0.1, server: , request: "GET /no-such-file.html HTTP/1.1", host: "127.0.0.1:8090"
```

**这行的结构**：

| 部分 | 含义 |
|---|---|
| `2026/12/09 15:10:22` | 时间 |
| `[error]` | 日志级别（debug/info/notice/**warn**/**error**/**crit**/alert/emerg） |
| `12345#12345` | 进程 PID # 线程 ID |
| `*87` | 连接号（同一个 TCP 连接的所有日志编号相同，便于串起来看） |
| `open() "..." failed (2: No such file or directory)` | **具体错误**：打不开文件，errno 2 = 文件不存在 |
| `client: 127.0.0.1` | 谁触发的 |
| `server: ` | 命中的 server_name（这里是 `_`，所以空着） |
| `request: "GET ..."` | 请求行 |
| `host: "127.0.0.1:8090"` | Host 头 |

**为什么 404 会记到 error.log**：404 是"客户端请求了不存在的东西"，本身不算严重，但 nginx 在**尝试打开文件失败**时记了一条 `[error]`。这是你排查"用户说 404 了但不知道请求的是哪个文件"的最直接证据——**日志里有完整路径**。

### 错误二：403 权限拒绝（更"严重"的错误）

```bash
mkdir -p /var/www/lab/private
echo "secret" > /var/www/lab/private/data.txt
chmod 700 /var/www/lab/private          # 只有 root 能进，www-data 进不去
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8090/private/data.txt
sudo tail -3 /var/log/nginx/lab.error.log
```

期望：状态码 `403`，error.log 出现：

```
... [error] ... open() "/var/www/lab/private/data.txt" failed (13: Permission denied), client: 127.0.0.1, ...
```

**errno 13 = Permission denied（权限不足）**，这是 403 的典型日志。对比前面 errno 2 = No such file（404）。

**恢复现场**：

```bash
chmod 755 /var/www/lab/private
```

**把这个对照记进笔记**：

| 状态码 | error.log 关键词 | 含义 |
|---|---|---|
| 404 | `failed (2: No such file or directory)` | 文件不存在 |
| 403 | `failed (13: Permission denied)` | 权限不够（目录/文件属主、权限位） |
| 499 | `client closed connection` | 客户端等不及主动断开（nginx 特有状态码） |
| 500 | `rewrite or internal redirection cycle` 等 | 配置逻辑死循环、脚本出错 |
| 502 | `connect() failed (111: Connection refused)` | 后端没起/端口不对（第 03 章） |
| 504 | `upstream timed out (110: Connection timed out)` | 后端处理超时（第 03 章） |

> 提示：Ubuntu 默认 `error_log` 级别是 `warn`，所以 `[info]`、`[notice]` 的内容看不到。有时你需要更细的日志，可以在 `error_log` 后加级别：`error_log /var/log/nginx/lab.error.log info;`。**上线时别开 debug，日志会爆盘**。

---

## 2.11 整理交付物

**交付物一：配置文件** — 已经在 `/etc/nginx/sites-available/lab.conf`，备份出来：

```bash
mkdir -p /root/nginx-lab-output
cp /etc/nginx/sites-available/lab.conf /root/nginx-lab-output/
```

**交付物二：实验记录表** — 用 2.5 的表格骨架，把"实际"和"原因"两列填满，**错的用红笔标注（或加粗）**，因为那是你真正学到东西的地方。

**交付物三：优先级总结（一句话版）** — 用自己的话写，不要抄我的。给你一个"看起来像人写的"版本：

> location 的匹配优先级是"**精确 > 优先前缀 > 正则 > 普通前缀**"。
> 具体走法是：先找完全相等的 `=`，有就直接用；没有就把所有前缀比一遍取最长的，
> 如果这个最长前缀带 `^~` 就直接用且不再看正则；否则按书写顺序试正则，
> 第一个匹配的用；正则全不中，才回到那个最长前缀；连前缀都没有就走 `/`。
> 最反直觉的两点是：**正则能打败更长的普通前缀**，而 **`^~` 能反过来封杀正则**。

**交付物四：一行访问日志的逐字段解释** — 抄 2.9 的表，但把例子换成你自己日志里真实的一行（从 `lab.access.log` 粘一条）。

---

## 2.12 验收演练：现场给 3 个地址，你先说再验证

任务书说"我现场给 3 个请求地址，你先说出会命中哪条规则，再实际验证"。自己先演练，用这 3 个（考官很可能会挑这种"有陷阱"的）：

| 考官可能给 | 你要秒答 | 验证命令 |
|---|---|---|
| `/prefix/static/a.css` | `^~ /prefix/static`，因为最长前缀且是 `^~`，正则被跳过 | `curl -s http://127.0.0.1:8090/prefix/static/a.css` |
| `/prefix/a.php` | `~ /prefix/.*\.php$`，最长前缀是普通 `/prefix`，不封杀正则，第一条正则就中 | `curl -s http://127.0.0.1:8090/prefix/a.php` |
| `/prefixx` | `/prefix`，前缀匹配不检查边界，只要开头一样就算 | `curl -s http://127.0.0.1:8090/prefixx` |

**回答时的表达模板**（显得你懂原理，不是背的）：

> "这条走的是优先前缀。因为所有前缀里最长的就是 `^~ /prefix/static`，而 `^~` 表示命中后不再检查正则，所以哪怕 `/prefix/.*\.php$` 这条正则是匹配的，也会被跳过。"

---

## 2.13 本章常见报错

| 现象 | 原因 | 解决 |
|---|---|---|
| `nginx: [emerg] unknown directive "log_format"` | 把 `log_format` 写进了 server/location 里 | 只能写在 `http{}`（或 `conf.d/*.conf`） |
| `nginx: [emerg] "location" directive is not allowed here` | location 写在了 http 里（漏了 server 块） | 检查 `{ }` 层级 |
| `nginx: [emerg] invalid regex` | 正则写错（括号没配对、转义错） | 用 `nginx -t` 的行号定位；`\.` 要写 `\\.` 在双引号字符串里 |
| 配了 location 但行为没变 | 顺序不是"从上到下"，是规则决定 | 按 2.4 流程重推；`nginx -T` 确认配置加载了 |
| `return 200` 中文乱码 | 没设 charset | `default_type "text/plain; charset=utf-8";` 或 `charset utf-8;` |
| 301 跳转改不回来 | 浏览器缓存了 301 | 用 curl 测、无痕窗口、或清浏览器缓存 |
| 访问 `/404.html` 反而 404 | `internal` 指令限制 | 这是**故意**的，去掉 `internal` 就能直接访问 |
| 请求 `/prefix/static/a.php` 觉得该给 PHP，结果返回静态文本 | `^~` 封杀正则 | 这是设计如此；要放行就去掉 `^~` 或不写这条 |

---

## 2.14 本章自检清单

- [ ] 能不看配置，说出 5 类 location 的写法
- [ ] 能默写"精确 > 优先前缀 > 正则 > 普通前缀"和完整四步流程
- [ ] 10 个请求全部预测过、验证过，错的原因写下来了
- [ ] 能解释"为什么 `/prefix/static/x.php` 不命中 php 正则"
- [ ] 自定义 404 页能正常显示
- [ ] 301 跳转能用 curl 验证
- [ ] 能逐字段解释一行 access.log（9 个字段）
- [ ] 在 error.log 里亲眼看到 `No such file` 和 `Permission denied` 两条
- [ ] 知道 errno 2 和 13 分别对应 404 和 403
