"""待测目录 -> 可访问的本地站点。

支持两种方式：
1) 静态站点（默认）：目录里（或 dist/ public/ build/ www/ site/ 下）有 index.html，
   平台用 Python 标准库起一个本地 HTTP 服务，绑在 127.0.0.1 的随机端口上。
2) 自定义启动命令：目录里放 webtest.json，例如
   {"command": ["python", "-m", "http.server", "{port}"], "port": null,
    "path": "/", "startup_timeout": 30}
   {port} / {root} 会被替换；端口可自己指定，也可以由平台分配。
"""
import json
import os
import socket
import subprocess
import threading
import time
from dataclasses import dataclass
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATIC_CANDIDATES = ("", "dist", "public", "build", "www", "site")


class TargetError(RuntimeError):
    """待测目录无法作为站点启动（给用户看的明确原因）。"""


class _QuietHandler(SimpleHTTPRequestHandler):
    """静态文件处理器：不刷访问日志，并禁用缓存（避免改代码后测到旧文件）。"""

    def log_message(self, format, *args):  # noqa: A002 - 覆盖标准库签名
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        super().end_headers()


@dataclass
class TargetServer:
    base_url: str
    name: str
    mode: str            # "static" | "command"
    root: Path
    log_path: str = None
    _httpd: object = None
    _thread: object = None
    _proc: object = None

    def stop(self):
        try:
            if self._httpd is not None:
                self._httpd.shutdown()
                self._httpd.server_close()
        except Exception:
            pass
        try:
            if self._proc is not None and self._proc.poll() is None:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=5)
                except Exception:
                    self._proc.kill()
        except Exception:
            pass


def read_config(target: Path):
    """读取目录里的 webtest.json（没有则返回空配置）。"""
    cfg_path = Path(target) / "webtest.json"
    if not cfg_path.is_file():
        return {}
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception as e:
        raise TargetError(f"webtest.json 不是合法 JSON：{e}")
    if not isinstance(cfg, dict):
        raise TargetError("webtest.json 顶层必须是对象")
    return cfg


def find_static_root(target: Path):
    """在目录（及其常见子目录）里找 index.html 所在目录。"""
    target = Path(target)
    for cand in STATIC_CANDIDATES:
        d = target / cand if cand else target
        if (d / "index.html").is_file():
            return d.resolve()
    return None


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _tail(path, n=25) -> str:
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-n:])
    except Exception:
        return ""


def _start_command_target(target: Path, cfg: dict, log_path):
    raw_cmd = cfg["command"]
    explicit_port = cfg.get("port")
    if isinstance(raw_cmd, str) and "{port}" not in raw_cmd and not explicit_port:
        raise TargetError('webtest.json 的 command 是字符串时，需指定 "port"，或在命令中写 "{port}" 占位符')
    if isinstance(raw_cmd, list) and not explicit_port and not any("{port}" in str(a) for a in raw_cmd):
        raise TargetError('webtest.json 的 command 是数组时，需指定 "port"，或在参数中写 "{port}" 占位符')

    port = int(explicit_port) if explicit_port else _free_port()
    env = os.environ.copy()
    env.update({str(k): str(v) for k, v in (cfg.get("env") or {}).items()})
    env["PORT"] = str(port)
    env["WEBTEST_PORT"] = str(port)

    if isinstance(raw_cmd, str):
        cmd = raw_cmd.replace("{port}", str(port)).replace("{root}", str(target))
        args, shell = cmd, True
    else:
        args = [str(a).replace("{port}", str(port)).replace("{root}", str(target)) for a in raw_cmd]
        shell = False

    log_file = Path(log_path) if log_path else (Path(target) / "webtest-target.log")
    fh = open(log_file, "a", encoding="utf-8", errors="replace")
    fh.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} start: {args} (port={port}) =====\n")
    fh.flush()
    proc = subprocess.Popen(args, cwd=str(target), shell=shell, stdout=fh, stderr=subprocess.STDOUT, env=env)

    deadline = time.time() + float(cfg.get("startup_timeout", 30))
    ready = False
    while time.time() < deadline:
        if proc.poll() is not None:
            fh.close()
            raise TargetError(f"启动命令提前退出（退出码 {proc.returncode}）。日志末尾：\n{_tail(log_file)}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                ready = True
                break
        except OSError:
            time.sleep(0.25)
    if not ready:
        proc.terminate()
        fh.close()
        raise TargetError(f"等待端口 {port} 就绪超时（{cfg.get('startup_timeout', 30)} 秒）。日志末尾：\n{_tail(log_file)}")

    path = str(cfg.get("path", "/"))
    if not path.startswith("/"):
        path = "/" + path
    return TargetServer(base_url=f"http://127.0.0.1:{port}{path}", name=target.name,
                        mode="command", root=target, log_path=str(log_file), _proc=proc)


def start_target(target, log_path=None) -> TargetServer:
    """把待测目录变成一个可访问的本地站点，返回 TargetServer（用完必须 stop）。"""
    target = Path(target).expanduser()
    if not target.exists():
        raise TargetError(f"目录不存在：{target}")
    if not target.is_dir():
        raise TargetError(f"不是目录：{target}")
    target = target.resolve()

    cfg = read_config(target)
    if cfg.get("command"):
        return _start_command_target(target, cfg, log_path)

    static_root = find_static_root(target)
    if static_root is None:
        raise TargetError(
            "在目录（或 dist/ public/ build/ www/ site/ 子目录）里没找到 index.html。"
            "请确认这是前端项目目录；如果站点需要启动命令，请在目录里放 webtest.json 指定 command。"
        )

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(static_root)))
    httpd.daemon_threads = True
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    port = httpd.server_address[1]
    return TargetServer(base_url=f"http://127.0.0.1:{port}/", name=target.name, mode="static",
                        root=static_root, _httpd=httpd, _thread=t)
