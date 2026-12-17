"""Isolated image, original video and GIF conversion worker."""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from PIL import Image
from yt_dlp import YoutubeDL
from yt_dlp.jsinterp import js_number_to_string

MEDIA_CONTEXT = {}
VIDEO_EXTENSIONS = {".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi", ".flv",
                    ".ts", ".mpeg", ".mpg", ".ogv", ".3gp"}
VIDEO_MIMETYPES = {"video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov",
                   "video/x-matroska": ".mkv", "video/x-msvideo": ".avi", "video/ogg": ".ogv",
                   "video/mp2t": ".ts", "video/mpeg": ".mpeg", "video/3gpp": ".3gp"}


def emit(kind: str, **data) -> None:
    print(json.dumps({"type": kind, **MEDIA_CONTEXT, **data}, ensure_ascii=False), flush=True)


def download_file(url: str, target: Path, image_only: bool = False, media_only: bool = False) -> Path | None:
    attempts = 1 if image_only or media_only else 3
    for attempt in range(attempts):
        try:
            with requests.get(url, stream=True, timeout=(6, 10) if image_only or media_only else (10, 25),
                              headers={"User-Agent": "Mozilla/5.0"}) as response:
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
                if image_only and not content_type.startswith("image/"):
                    return None
                if media_only:
                    if not content_type.startswith(("image/", "video/")) or "mpegurl" in content_type:
                        return None
                    if content_type.startswith("video/"):
                        target = target.with_suffix(VIDEO_MIMETYPES.get(content_type, ".bin"))
                total = int(response.headers.get("Content-Length", 0))
                received = 0
                with target.open("wb") as output:
                    for chunk in response.iter_content(128 * 1024):
                        output.write(chunk)
                        received += len(chunk)
                        emit("progress", stage="下载中", progress=received / total if total else None)
            return target
        except requests.RequestException as error:
            status = error.response.status_code if error.response is not None else None
            if attempt == attempts - 1 or status is not None and status < 500:
                raise
            emit("log", text=f"网络中断，正在重试（{attempt + 1}/2）。")
            time.sleep(attempt + 1)


class Logger:
    def debug(self, text):
        if not text.startswith("[debug]"):
            emit("log", text=text)

    def warning(self, text):
        emit("log", text=text)

    def error(self, text):
        emit("log", text=text)


def x_media_items(url: str) -> list[dict] | None:
    parsed = urlparse(url)
    if parsed.hostname not in {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}:
        return None
    match = re.search(r"/status/(\d+)", parsed.path)
    if not match:
        return None
    number_match = re.search(r"/(?:photo|video)/(\d+)", parsed.path)
    media = []
    try:
        token = js_number_to_string(int(match.group(1)) / 1e15 * math.pi, 36).translate(str.maketrans("", "", "0."))
        response = requests.get("https://cdn.syndication.twimg.com/tweet-result",
                                params={"id": match.group(1), "lang": "en", "token": token},
                                headers={"User-Agent": "Googlebot"}, timeout=(8, 18))
        response.raise_for_status()
        media = response.json().get("mediaDetails", [])
    except (requests.RequestException, ValueError, KeyError) as error:
        emit("log", text="媒体列表暂时未能读取，正在尝试备用方式：" + str(error))
    if not media:
        try:
            with YoutubeDL({"quiet": True, "logger": Logger(), "socket_timeout": 15,
                            "extractor_retries": 1}) as downloader:
                extractor = downloader.get_info_extractor("Twitter")
                extractor.initialize()
                status = extractor._extract_status(match.group(1))
                media = status.get("extended_entities", {}).get("media", [])
        except Exception as error:
            emit("log", text="备用媒体列表暂不可用：" + str(error))
            return None
        if not media:
            return None
    if number_match:
        index = int(number_match.group(1)) - 1
        if index < 0 or index >= len(media):
            raise ValueError(f"这条帖子只有 {len(media)} 项媒体，链接中的序号无效。")
        selected = [(index + 1, media[index])]
    else:
        selected = list(enumerate(media, 1))
    items = []
    for number, item in selected:
        if item.get("type") == "photo":
            address = item["media_url_https"]
            address += ("&" if "?" in address else "?") + "name=orig"
            items.append({"number": number, "url": address, "suffix": ".bin", "source_type": "photo"})
            continue
        variants = [variant for variant in item.get("video_info", {}).get("variants", [])
                    if variant.get("content_type") == "video/mp4"]
        if variants:
            address = max(variants, key=lambda variant: variant.get("bitrate", 0))["url"]
            items.append({"number": number, "url": address, "suffix": ".mp4",
                          "source_type": item.get("type", "video")})
        else:
            items.append({"number": number, "page_url": f"https://x.com/i/status/{match.group(1)}/video/{number}",
                          "source_type": item.get("type", "video")})
    return items


def twitter_animation_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.hostname == "video.twimg.com" and parsed.path.startswith("/tweet_video/")


def extractor_source_type(entry: dict) -> str | None:
    """Twitter animation URLs retain an explicit hint after yt-dlp flattens media metadata."""
    candidates = [entry.get("url")]
    for key in ("formats", "requested_formats", "requested_downloads"):
        candidates.extend(item.get("url") for item in entry.get(key) or [])
    if any(twitter_animation_url(address) for address in candidates if address):
        return "animated_gif"
    return None


def fetch_media(url: str, directory: Path, ffmpeg: str | None,
                source_types: dict[str, str] | None = None) -> list[Path]:
    emit("progress", stage="识别链接", progress=None)
    parsed = urlparse(url)
    formats = {"gif", "jpg", "jpeg", "png", "webp", "avif", "bmp", "tif", "tiff"}
    format_hint = parse_qs(parsed.query).get("format", [""])[0].lower()
    if parsed.path.lower().endswith(tuple("." + extension for extension in formats)) or format_hint in formats:
        return [download_file(url, directory / "image.bin")]
    video_extension = Path(parsed.path).suffix.lower()
    if video_extension in VIDEO_EXTENSIONS:
        result = download_file(url, directory / ("source" + video_extension))
        if source_types is not None and twitter_animation_url(url):
            source_types[str(result.resolve())] = "animated_gif"
        return [result]
    try:
        media = download_file(url, directory / "media.bin", media_only=True)
        if media:
            return [media]
    except requests.RequestException:
        pass

    def progress(data):
        if data["status"] == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            emit("progress", stage="下载中", progress=data.get("downloaded_bytes", 0) / total if total else None)

    whole_x_post = parsed.hostname in {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"} and re.search(r"/status/\d+/?$", parsed.path)
    options = {"outtmpl": str(directory / "source.%(autonumber)s.%(ext)s"), "noplaylist": not whole_x_post,
               "format": "bestvideo*+bestaudio/best" if ffmpeg else "best[acodec!=none][vcodec!=none]/best",
               "quiet": True,
               "logger": Logger(), "progress_hooks": [progress], "socket_timeout": 20,
               "retries": 2, "fragment_retries": 2, "windowsfilenames": True}
    if ffmpeg:
        options["ffmpeg_location"] = str(Path(ffmpeg).parent)
    with YoutubeDL(options) as downloader:
        info = downloader.extract_info(url, download=True)
        entries = list(info["entries"]) if info.get("entries") is not None else [info]
        results = []
        for entry in entries:
            if not entry:
                continue
            # The first requested download can be a deleted video-only component after a merge.
            requested = entry.get("requested_downloads") or []
            candidates = [entry.get("filepath"), downloader.prepare_filename(entry)]
            candidates.extend(item.get("filepath") for item in requested)
            result = next((Path(path) for path in candidates if path and Path(path).is_file()), None)
            if result and result not in results:
                results.append(result)
                source_type = extractor_source_type(entry)
                if source_types is not None and source_type:
                    source_types[str(result.resolve())] = source_type
        if not results:
            candidates = [p for p in directory.glob("source.*") if p.suffix not in {".part", ".ytdl", ".json"}]
            if not candidates:
                raise ValueError("下载没有生成媒体文件。")
            results = sorted(candidates)
        return results


def inspect_image(source: Path):
    try:
        image = Image.open(source)
        image.verify()
        with Image.open(source) as opened:
            return {"format": opened.format, "size": opened.size,
                    "animated": opened.format in {"GIF", "PNG", "WEBP", "AVIF"} and getattr(opened, "n_frames", 1) > 1}
    except (OSError, ValueError, SyntaxError):
        return None


def convert(source: Path, directory: Path, config: dict) -> Path:
    if not config.get("ffmpeg") or not config.get("ffprobe"):
        raise ValueError("保存照片无需视频转换组件；转换 GIF 需要本机安装 FFmpeg。")
    probe = subprocess.run([config["ffprobe"], "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=avg_frame_rate:format=duration", "-of", "json", str(source)],
                           capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
    if probe.returncode:
        raise ValueError("这个链接中的内容无法识别为可转换的视频。")
    metadata = json.loads(probe.stdout)
    duration = float(metadata.get("format", {}).get("duration") or 0)
    limit, max_fps, dither = {"standard": (480, 15, "bayer:bayer_scale=3"),
                              "clear": (960, 25, "sierra2_4a"),
                              "small": (360, 10, "bayer:bayer_scale=4")}[config["quality"]]
    try:
        frame_rate = float(Fraction(metadata["streams"][0]["avg_frame_rate"]))
        fps = min(max_fps, frame_rate) if frame_rate > 0 else max_fps
    except (ValueError, KeyError, IndexError, ZeroDivisionError):
        fps = max_fps
    scale = f"fps={fps},scale=w='min({limit},iw)':h='min({limit},ih)':force_original_aspect_ratio=decrease:flags=lanczos"
    filters = f"[0:v]{scale},split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither={dither}"
    output = directory / "converted.gif"
    command = [config["ffmpeg"], "-hide_banner", "-loglevel", "error", "-i", str(source),
               "-filter_complex", filters, "-an", "-loop", "0", "-progress", "pipe:1", "-nostats", str(output)]
    emit("progress", stage="转换 GIF", progress=0 if duration else None)
    with (directory / "ffmpeg.log").open("w", encoding="utf-8") as errors:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, text=True,
                                   encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
        for line in process.stdout:
            if line.startswith("out_time_us=") and duration:
                try:
                    value = float(line.partition("=")[2]) / 1_000_000 / duration
                    emit("progress", stage="转换 GIF", progress=min(.99, value))
                except ValueError:
                    pass
        code = process.wait()
        process.stdout.close()
    if code:
        raise ValueError("GIF 转换失败：" + (directory / "ffmpeg.log").read_text(encoding="utf-8")[-1000:])
    with Image.open(output) as image:
        if image.format != "GIF":
            raise ValueError("生成的 GIF 文件校验失败。")
    return output


def inspect_video(source: Path, ffprobe: str | None) -> dict:
    """Inspect when available, while allowing direct original downloads without FFmpeg."""
    extension = source.suffix.lower() if source.suffix.lower() in VIDEO_EXTENSIONS else None
    with source.open("rb") as content:
        signature = content.read(512)
    if signature.lstrip(b"\xef\xbb\xbf \r\n\t").startswith((b"<", b"{", b"[")):
        raise ValueError("链接返回的是网页或接口数据，未返回视频文件，请复制公开的视频链接。")
    container_signatures = [
        (signature[4:8] in {b"ftyp", b"moov", b"mdat", b"free", b"wide", b"moof", b"skip"}, {".mp4", ".m4v", ".mov", ".3gp"}, ".mp4"),
        (signature.startswith(b"\x1a\x45\xdf\xa3"), {".webm", ".mkv"}, ".webm"),
        (signature.startswith(b"RIFF") and signature[8:12] == b"AVI ", {".avi"}, ".avi"),
        (signature.startswith(b"FLV"), {".flv"}, ".flv"),
        (signature.startswith(b"OggS"), {".ogv"}, ".ogv"),
        (signature.startswith(b"\x00\x00\x01"), {".mpeg", ".mpg"}, ".mpeg"),
        (signature.startswith(b"G") and len(signature) > 188 and signature[188:189] == b"G", {".ts"}, ".ts"),
    ]
    detected = next(((extensions, suffix) for matches, extensions, suffix in container_signatures if matches), None)
    if detected and extension not in detected[0]:
        extension = detected[1]
    if not extension:
        extension = detected[1] if detected else None
    details = {"extension": extension, "width": 0, "height": 0, "frames": 0, "duration": 0}
    if source.stat().st_size == 0:
        raise ValueError("下载到的视频文件为空，请检查原链接。")
    if not ffprobe and not detected:
        raise ValueError("下载内容没有可识别的视频文件标识，请检查链接，或安装 FFmpeg 后重试。")
    if ffprobe:
        probe = subprocess.run([ffprobe, "-v", "error", "-show_entries",
                                "stream=codec_type,width,height,nb_frames:format=format_name,duration", "-of", "json", str(source)],
                               capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
        if probe.returncode:
            raise ValueError("下载内容不是可识别的视频，请检查链接是否直接指向视频。")
        metadata = json.loads(probe.stdout)
        stream = next((item for item in metadata.get("streams", []) if item.get("codec_type") == "video"), None)
        if not stream:
            raise ValueError("下载内容不含视频画面。")
        details.update(width=stream.get("width", 0), height=stream.get("height", 0))
        for key, value in (("frames", stream.get("nb_frames")), ("duration", metadata.get("format", {}).get("duration"))):
            try:
                details[key] = int(value) if key == "frames" else float(value)
            except (TypeError, ValueError):
                pass
        if not extension:
            container = metadata.get("format", {}).get("format_name", "")
            for names, suffix in (({"mov", "mp4", "m4a", "3gp", "mj2"}, ".mp4"),
                                  ({"matroska", "webm"}, ".mkv"), ({"avi"}, ".avi"),
                                  ({"mpegts"}, ".ts"), ({"mpeg"}, ".mpeg"), ({"ogg"}, ".ogv")):
                if names.intersection(container.split(",")):
                    extension = suffix
                    break
    if not extension:
        raise ValueError("无法识别视频格式，请安装 FFmpeg 后重试，或提供以 MP4 / WebM 等结尾的视频直链。")
    details["extension"] = extension
    return details


def save_media(source: Path, directory: Path, config: dict):
    mode = config.get("media_mode", "auto")
    if mode not in {"auto", "gif", "video"}:
        raise ValueError("保存方式无效，请重新选择。")
    image = inspect_image(source)
    extra_video = None
    if image and image["format"] == "GIF":
        result, extension, media_type, media_kind = source, ".gif", "GIF 动图" if image["animated"] else "静态 GIF", "gif"
    elif image and (not image["animated"] or mode == "video"):
        photo_formats = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "AVIF": ".avif",
                         "BMP": ".bmp", "TIFF": ".tiff"}
        extension = photo_formats.get(image["format"], ".png")
        if image["format"] not in photo_formats:
            result = directory / "converted.png"
            with Image.open(source) as opened:
                opened.save(result, "PNG")
        else:
            result = source
        media_type, media_kind = "动画图片" if image["animated"] else "静态图片", "image"
    elif not image and (mode == "video" or mode == "auto" and config.get("source_type") != "animated_gif"):
        details = inspect_video(source, config.get("ffprobe"))
        result, extension, media_type, media_kind = source, details.pop("extension"), "原视频", "video"
    else:
        result, extension, media_type, media_kind = convert(source, directory, config), ".gif", "GIF 动图", "gif"
    if media_kind != "video":
        with Image.open(result) as saved:
            width, height = saved.size
            details = {"width": width, "height": height, "frames": getattr(saved, "n_frames", 1)}
    final = Path(config["output_base"] + extension)
    staging = Path(config["staging"])
    shutil.copyfile(result, staging)
    os.replace(staging, final)
    if config.get("keep_video") and not image and media_kind == "gif":
        video = final.with_suffix(source.suffix)
        video_staging = staging.with_suffix(".video.part")
        try:
            shutil.copyfile(source, video_staging)
            os.replace(video_staging, video)
            extra_video = str(video)
        except OSError as error:
            video_staging.unlink(missing_ok=True)
            emit("log", text="GIF 已保存，保留原视频时出错：" + str(error))
    emit("done", path=str(final), media_type=media_type, media_kind=media_kind,
         size=final.stat().st_size, video=extra_video, **details)


def main():
    config = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    directory = Path(config["job_dir"])
    emit("progress", stage="识别整条帖子", progress=None)
    items = x_media_items(config["url"])
    if items is None:
        source_types = {}
        sources = fetch_media(config["url"], directory, config["ffmpeg"], source_types=source_types)
        items = [{"number": i, "source": source, "source_type": source_types.get(str(source.resolve()))}
                 for i, source in enumerate(sources, 1)]
    total = len(items)
    successes = 0
    for position, item in enumerate(items, 1):
        MEDIA_CONTEXT.update(media_index=position, media_total=total, media_number=item["number"])
        emit("media")
        item_directory = directory / f"media-{position:02d}"
        item_directory.mkdir()
        item_config = dict(config)
        item_config["source_type"] = item.get("source_type")
        if total > 1 or item["number"] > 1:
            item_config["output_base"] += f"_{item['number']:02d}"
        try:
            if "source" in item:
                source = item["source"]
            elif "url" in item:
                source = download_file(item["url"], item_directory / ("source" + item["suffix"]))
            else:
                source = fetch_media(item["page_url"], item_directory, config["ffmpeg"])[0]
            save_media(source, item_directory, item_config)
            successes += 1
        except Exception as error:
            emit("error", message=str(error))
        finally:
            Path(config["staging"]).unlink(missing_ok=True)
            Path(config["staging"]).with_suffix(".video.part").unlink(missing_ok=True)
    MEDIA_CONTEXT.clear()
    emit("media_group_done", success=successes, total=total)
    if successes != total:
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        emit("error", message=str(error))
        sys.exit(1)
