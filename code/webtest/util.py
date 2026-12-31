"""通用小工具：时间、ID、JSON 原子读写。"""
import datetime
import json
import os
import time
import uuid
from pathlib import Path


def now_iso() -> str:
    """本地时间的可读时间戳（秒级）。"""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def new_run_id(prefix: str = "run") -> str:
    """生成全局唯一的运行编号，如 run-20261231-113500-a1b2。"""
    return f"{prefix}-{datetime.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"


def read_json(path, default=None):
    """读取 JSON；文件不存在或损坏时返回 default，绝不抛异常。"""
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, obj, retries: int = 4) -> None:
    """原子写 JSON：先写 .tmp 再 replace，避免读到半截文件（Web 端会并发读）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, indent=2)
    tmp = p.with_name(p.name + ".tmp")
    for i in range(retries):
        try:
            tmp.write_text(data, encoding="utf-8")
            os.replace(tmp, p)
            return
        except PermissionError:
            # Windows 上读者可能短暂占用目标文件，稍等重试
            if i == retries - 1:
                raise
            time.sleep(0.03 * (i + 1))
