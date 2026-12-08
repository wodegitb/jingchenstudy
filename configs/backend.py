#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简易后端：用于 nginx 反向代理 / 负载均衡实验

用法：
    python3 backend.py 9001 backend-9001

功能：
  - 任意路径：返回一行纯文本，含实例名、端口、收到的路径、后端看到的客户端 IP
  - /ip 或 /json 开头：返回 JSON，包含完整请求头和客户端地址（用来证明 header 传递）
  - /slow 开头：先睡 3 秒再返回，用来制造 504
"""
import sys
import time
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9001
NAME = sys.argv[2] if len(sys.argv) > 2 else "backend-%d" % PORT


class Handler(BaseHTTPRequestHandler):
    server_version = "DemoBackend/" + NAME
    sys_version = ""

    def _send(self, code, body, ctype):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/slow"):
            time.sleep(3)

        if self.path.startswith("/ip") or self.path.startswith("/json"):
            info = {
                "backend": NAME,
                "port": PORT,
                "path": self.path,
                # TCP 层的对端地址：经过 nginx 代理后这里只会是 nginx 的地址
                "client_ip_seen_by_backend": self.client_address[0],
                # 收到的全部请求头：X-Real-IP / X-Forwarded-For 在这里
                "headers": {k: v for k, v in self.headers.items()},
            }
            self._send(200, json.dumps(info, ensure_ascii=False, indent=2),
                       "application/json; charset=utf-8")
        else:
            self._send(
                200,
                "%s port=%d path=%s from=%s" % (NAME, PORT, self.path, self.client_address[0]),
                "text/plain; charset=utf-8",
            )

    def log_message(self, fmt, *args):
        # 访问日志打到标准错误，重定向到文件后就能看到每个请求
        sys.stderr.write("[%s] %s %s\n" % (NAME, self.address_string(), fmt % args))
        sys.stderr.flush()


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
