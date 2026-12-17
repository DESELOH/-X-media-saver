"""Cancellable batch execution for the GIF Saver desktop app."""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
import winreg
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent


def extract_links(text):
    links = []
    seen = set()
    for found in re.findall(r'https?://[^\s<>"\']+', text):
        url = found.rstrip('。，；、）】>')
        parsed = urlparse(url)
        match = re.search(r"/status/(\d+)(?:/(?:photo|video)/(\d+))?", parsed.path)
        key = ("x", *match.groups()) if match and parsed.hostname in {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"} else url
        if key not in seen:
            seen.add(key)
            links.append(url)
    if not links:
        raise ValueError("请先粘贴一个 http 或 https 链接。")
    for link in links:
        if not urlparse(link).hostname:
            raise ValueError("链接格式不完整，请重新复制。")
    return links


def find_media_tool(name):
    found = shutil.which(name)
    if found:
        return found
    winget = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WinGet/Packages"
    candidates = list(winget.glob(f"Gyan.FFmpeg*/ffmpeg*/bin/{name}.exe"))
    if candidates:
        return str(candidates[-1])
    raise ValueError("找不到 FFmpeg，请检查本机安装。")


def worker_environment():
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    if not any(key.lower() in {"http_proxy", "https_proxy", "all_proxy"} for key in env):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
                enabled = winreg.QueryValueEx(key, "ProxyEnable")[0]
                server = winreg.QueryValueEx(key, "ProxyServer")[0]
            if enabled and server:
                proxies = dict(part.split("=", 1) for part in server.split(";") if "=" in part)
                for protocol in ("http", "https"):
                    address = proxies.get(protocol) if proxies else server
                    if address:
                        env[protocol.upper() + "_PROXY"] = address if "://" in address else "http://" + address
        except OSError:
            pass
    return env


class DownloadManager:
    def __init__(self):
        self.events = queue.Queue()
        self.cancelled = threading.Event()
        self.thread = None
        self.process = None
        self.lock = threading.Lock()

    def start(self, links, folder, quality, keep_video=False, mode="auto"):
        if self.thread and self.thread.is_alive():
            raise ValueError("上一次任务还在停止，请稍等。")
        if mode not in {"auto", "gif", "video"}:
            raise ValueError("请选择自动识别、保存 GIF 或保存视频。")
        tools = {}
        for name in ("ffmpeg", "ffprobe"):
            try:
                tools[name] = find_media_tool(name)
            except ValueError:
                tools[name] = None
        folder = Path(folder).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=True)
        self.cancelled.clear()
        self.events = queue.Queue()
        self.thread = threading.Thread(target=self._run, args=(links, folder, quality, keep_video, tools, mode), daemon=True)
        self.thread.start()

    def _run(self, links, folder, quality, keep_video, tools, mode):
        success = 0
        files_saved = 0
        failures = 0
        for index, url in enumerate(links):
            if self.cancelled.is_set():
                break
            self.events.put({"type": "job", "index": index, "url": url, "total": len(links)})
            token = uuid.uuid4().hex[:8]
            base = folder / ("保存_" + datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + token)
            staging = folder / (".gif-saver-" + token + ".part")
            (ROOT / ".jobs").mkdir(exist_ok=True)
            try:
                with tempfile.TemporaryDirectory(prefix="job-", dir=ROOT / ".jobs") as temporary:
                    config = {"url": url, "job_dir": temporary, "output_base": str(base),
                              "staging": str(staging), "quality": quality, "keep_video": keep_video,
                              "media_mode": mode, **tools}
                    config_file = Path(temporary) / "job.json"
                    config_file.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
                    env = worker_environment()
                    process = subprocess.Popen([str(ROOT / ".venv/Scripts/python.exe"), "-u",
                                                str(ROOT / "media_worker.py"), str(config_file)],
                                               cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                               text=True, encoding="utf-8", errors="replace", env=env,
                                               creationflags=subprocess.CREATE_NO_WINDOW)
                    with self.lock:
                        self.process = process
                    if self.cancelled.is_set():
                        self._kill_process(process)
                    complete = False
                    reported_error = False
                    for line in process.stdout:
                        try:
                            event = json.loads(line)
                            if not isinstance(event, dict) or "type" not in event:
                                raise ValueError()
                        except (ValueError, TypeError):
                            event = {"type": "log", "text": line.rstrip()}
                        event["index"] = index
                        self.events.put(event)
                        complete |= event["type"] == "done"
                        reported_error |= event["type"] == "error"
                        if event["type"] == "done":
                            files_saved += 1 + bool(event.get("video"))
                        failures += event["type"] == "error"
                    code = process.wait()
                    process.stdout.close()
                    if complete and code == 0:
                        success += 1
                    elif not self.cancelled.is_set() and not reported_error:
                        self.events.put({"type": "error", "index": index, "message": f"下载进程结束，退出码 {code}。"})
                        failures += 1
            except Exception as error:
                if not self.cancelled.is_set():
                    self.events.put({"type": "error", "index": index, "message": str(error)})
                    failures += 1
            finally:
                with self.lock:
                    self.process = None
                staging.unlink(missing_ok=True)
                staging.with_suffix(".video.part").unlink(missing_ok=True)
        self.events.put({"type": "batch_done", "success": success, "total": len(links),
                         "files_saved": files_saved, "failures": failures, "cancelled": self.cancelled.is_set()})

    @staticmethod
    def _kill_process(process):
        if process.poll() is None:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=8)

    def stop(self):
        self.cancelled.set()
        with self.lock:
            process = self.process
        if process:
            threading.Thread(target=self._kill_process, args=(process,), daemon=True).start()
