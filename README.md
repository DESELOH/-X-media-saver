# 素材收纳盒 Media Saver

**照片、GIF、视频，一处收好。**  
**Save photos, GIFs, and videos in one place.**

一款 Windows 桌面媒体下载工具。粘贴 X / Twitter 帖子、图片或视频链接，即可批量保存内容，也能把视频转换成循环 GIF。

A Windows desktop media downloader for X / Twitter posts, direct image links, and video links. Save multiple items in a batch, or turn videos into looping GIFs.

**Windows · Python 3.11 · 照片 / Photos · GIF · 视频 / Videos · MIT**

![素材收纳盒 Media Saver screenshot](docs/screenshot.png)

> 当前提供源码版，界面为中文，本文档提供中英双语说明。  
> This is a source release with a Chinese interface and bilingual documentation.

## 动图示例 · GIF examples

两张已保存的 GIF 示例，点击图片可查看原文件。  
Two saved GIF examples. Click either image to view the original file.

| 猫猫动图 · Cats | 装忙中 · Busy mode |
| :---: | :---: |
| [<img src="docs/demo-cats.gif" alt="猫猫动图 Cats GIF" width="320">](docs/demo-cats.gif) | [<img src="docs/demo-working.gif" alt="装忙中 Busy mode GIF" width="258">](docs/demo-working.gif) |

## 功能亮点 · Features

| 功能 Feature | 说明 Details |
| --- | --- |
| 整帖保存 · Full-post downloads | 一次保存 X 帖子的全部媒体。Save all media from an X post in one batch. |
| 指定媒体 · Selected media | 支持 `/photo/2`、`/video/2` 等带序号链接。Use numbered links to save a specific item. |
| 原图保存 · Original images | JPG、PNG、WebP、AVIF、BMP、TIFF 保留原文件。Keep supported photos in their original format and dimensions. |
| GIF 保存 · GIF downloads | GIF 直链保留原文件和动画。Download existing GIFs without changing the file. |
| 视频保存 · Video downloads | 保留下载到的视频及原有音轨。Save source video files with their existing audio tracks. |
| 视频转 GIF · Video to GIF | 三档画质，生成循环动图，可同时保留视频。Create looping GIFs with three presets and optionally keep the video. |
| 批量与去重 · Batch and deduplication | 支持多条链接和分享文案，同一 X 帖子的入口别名自动去重。Paste multiple links or shared text; equivalent X post links are deduplicated. |
| 任务控制 · Task controls | 查看进度、停止任务、查看日志、打开文件。Track progress, stop tasks, inspect logs, and open saved files. |

也支持部分网站的公开视频链接，实际兼容性取决于下载组件、网站规则与内容的公开访问状态。

Some public video pages are also supported. Compatibility depends on the download component, website rules, and whether the content is publicly accessible.

## 安装与启动 · Installation

### 1. 下载源码 · Download the source

在本仓库点击 **Code → Download ZIP**，解压后，在包含 `README.md` 和 `gif_saver.py` 的文件夹中打开 PowerShell。

Click **Code → Download ZIP**, extract the archive, and open PowerShell in the folder containing `README.md` and `gif_saver.py`.

### 2. 安装依赖 · Install dependencies

安装 [Python 3.11](https://www.python.org/downloads/windows/)，然后运行：  
Install [Python 3.11](https://www.python.org/downloads/windows/), then run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

首次安装需要联网下载依赖。  
An internet connection is required to install the dependencies.

### 3. 按需安装 FFmpeg · Install FFmpeg when needed

**视频转 GIF，以及合并独立音视频流，需要 FFmpeg。** 普通照片、现有 GIF 和直接视频文件的保存无需 FFmpeg。

**FFmpeg is required for video-to-GIF conversion and merging separate video/audio streams.** Downloading photos, existing GIFs, and direct video files does not require it.

```powershell
winget install --id Gyan.FFmpeg -e
```

安装后重新打开 PowerShell，并检查：  
After installation, reopen PowerShell and check:

```powershell
ffmpeg -version
ffprobe -version
```

### 4. 启动软件 · Launch the app

双击 **启动素材收纳盒.vbs**，或运行以下命令。遇到启动问题时，命令行可以显示错误信息。

Double-click **启动素材收纳盒.vbs**, or run the command below. Launching from PowerShell lets you see startup errors.

```powershell
.\.venv\Scripts\python.exe gif_saver.py
```

## 使用方法 · How to use

1. **粘贴链接 · Paste links**  
   点击 **从剪贴板粘贴**，或把链接、含链接的分享文案粘贴到输入框；多条链接可以换行输入。  
   Click **从剪贴板粘贴** (Paste from clipboard), or paste links/shared text into the input. Multiple links can be entered on separate lines.

2. **选择模式 · Choose a mode**  
   选择 **智能保存**、**原视频** 或 **转为 GIF**，具体区别见下表。  
   Choose **智能保存** (Smart), **原视频** (Original video), or **转为 GIF** (Convert to GIF). See the comparison below.

3. **设置目录 · Choose a folder**  
   点击 **选择目录**。默认目录为桌面的 **GIF动图**，照片、GIF 和视频都保存到所选目录。  
   Click **选择目录** (Choose folder). The default is **GIF动图** on your Desktop; all media types use the selected folder.

4. **开始保存 · Start saving**  
   点击 **开始保存**，或按 `Ctrl + Enter`。转换 GIF 时可以设置画质，并勾选 **转换 GIF 时保留视频**。  
   Click **开始保存** (Start saving), or press `Ctrl + Enter`. For GIF conversion, choose a quality preset and optionally enable **转换 GIF 时保留视频** (Keep video when converting to GIF).

5. **查看结果 · View results**  
   双击完成的条目打开文件，点击 **打开下载目录** 查看全部文件，点击 **查看日志** 排查失败原因。  
   Double-click a completed item to open it. Use **打开下载目录** (Open download folder) to view files, or **查看日志** (View logs) to investigate failures.

单项失败后会继续处理其他项目。停止任务会保留已经保存完成的文件。  
An individual failure does not stop the remaining items. Stopping a task preserves completed downloads.

## 保存模式 · Download modes

| 内容 Media | 智能保存 Smart（默认 Default） | 原视频 Original video | 转为 GIF Convert to GIF |
| --- | --- | --- | --- |
| 普通照片 Photos | 原图 Original | 原图 Original | 原图 Original |
| 现有 GIF Existing GIFs | 原 GIF Original GIF | 原 GIF Original GIF | 原 GIF Original GIF |
| X 动图 X animations served as video | 循环 GIF Looping GIF | 视频 Video | 循环 GIF Looping GIF |
| 普通视频 Videos | 视频 Video | 视频 Video | 循环 GIF Looping GIF |

保存视频不套用 GIF 的尺寸或帧率限制，保留下载到的画质和已有声音。文件格式取决于来源，可能为 MP4、WebM 等。来源本身没有声音时，保存后也无声。

Video downloads do not use the GIF resolution or frame-rate limits. They retain the downloaded quality and existing audio. The file format depends on the source, such as MP4 or WebM. A silent source remains silent.

**转换 GIF 时保留视频** 仅在视频实际转换为 GIF 时生效。选择 **原视频** 模式时，无需勾选。  
**Keep video when converting to GIF** applies only when a video is converted into a GIF. It is unnecessary in **Original video** mode.

## 链接示例 · Link examples

以下为格式示例，请替换 `username` 和 `POST_ID`。  
These are format examples. Replace `username` and `POST_ID` with real values.

```text
# 整条帖子 / Entire post
https://x.com/username/status/POST_ID
https://x.com/i/status/POST_ID

# 仅第 2 项 / Only the second media item
https://x.com/username/status/POST_ID/photo/2
```

整帖有多项媒体时按原顺序保存，文件名末尾的 `_01`、`_02` 对应媒体序号。链接中的 `photo` 或 `video` 不决定输出格式，软件按实际内容和所选模式处理。

Media from a post is saved in its original order, with filename suffixes such as `_01` and `_02`. The `photo` or `video` URL segment does not determine the output format; actual media content and your selected mode do.

## GIF 画质 · GIF quality

| 选项 Preset | 长边上限 Max. long edge | 帧率上限 Max. frame rate |
| --- | --- | --- |
| 标准 Standard | 480 px | 15 fps |
| 清晰 Clear | 960 px | 25 fps |
| 小文件 Small file | 360 px | 10 fps |

保持画面比例，不放大低分辨率内容，也不提高到源视频帧率以上。这些设置只影响转换生成的 GIF，原图、现有 GIF 和直接保存的视频不受影响。

Conversion preserves the aspect ratio, does not upscale small sources, and does not exceed the source frame rate. These settings affect converted GIFs only, not original photos, existing GIFs, or video downloads.

## 常见问题 · FAQ

**国内网络能用吗？ · Does it work on networks in mainland China?**

取决于链接能否被当前网络访问。软件沿用 Windows 系统代理和已有的终端代理环境；下载 X 内容需要能够访问 X 及其媒体服务器。  
It depends on whether your network can reach the source. The app uses Windows system proxy settings and existing proxy environment variables. X downloads require access to X and its media servers.

**为什么 X 上的 GIF 可以存成 MP4？ · Why can an X GIF be saved as MP4?**

X 经常用 MP4 提供动图。选择 **原视频** 即可保存这个文件，选择 **智能保存** 或 **转为 GIF** 则生成循环 GIF。  
X often serves animations as MP4 files. **Original video** saves that file; **Smart** and **Convert to GIF** turn it into a looping GIF.

**为什么没有声音？ · Why is there no audio?**

GIF 格式不支持声音，X 动图的视频源也通常没有音轨。保存视频只保留来源已有的声音。  
GIF does not support audio, and X animation sources are often silent. Video downloads preserve audio only when the source includes it.

**为什么下载失败？ · Why did a download fail?**

可能是网络超时、内容删除、登录限制、验证码或网站规则变化。点击 **查看日志** 获取具体原因。  
Possible causes include network timeouts, deleted content, login restrictions, CAPTCHAs, or website changes. Click **查看日志** (View logs) for details.

**找不到 FFmpeg 怎么办？ · What if FFmpeg is missing?**

按安装章节安装 `ffmpeg` 和 `ffprobe`。程序会检查 PATH 和常见 WinGet 安装目录。  
Install `ffmpeg` and `ffprobe` as described above. The app checks PATH and common WinGet installation locations.

## 项目结构 · Project structure

```text
gif_saver.py              桌面界面 / Desktop interface
ui_components.py          界面组件与图标 / UI components and icons
download_manager.py       任务与代理环境 / Tasks and proxy environment
media_worker.py           媒体下载与转换 / Media downloading and conversion
requirements.txt          Python 依赖 / Python dependencies
启动素材收纳盒.vbs        启动入口 / Windows launcher
GifSaver.ico              软件图标 / App icon
docs/screenshot.png       界面截图 / Screenshot
LICENSE                   MIT 许可证 / MIT license
```

## 验证情况 · Validation

- 整帖保存 5 个 X GIF、媒体序号选择、重复链接去重。  
  Downloaded five X GIFs from one post; checked media selection and duplicate-link handling.
- 图片与 GIF 原文件保存、带音轨的 MP4 保存、视频转 GIF。  
  Checked original image/GIF preservation, MP4 downloads with audio, and GIF conversion.
- 三种模式、附带视频、失败继续、停止任务和临时文件清理。  
  Checked all three modes, companion videos, failure recovery, cancellation, and temporary-file cleanup.

## 使用的组件 · Built with

- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [Requests](https://requests.readthedocs.io/)
- [Pillow](https://pillow.readthedocs.io/)
- [FFmpeg](https://ffmpeg.org/)

界面图标在本地绘制，运行时无需加载远程字体或美术素材。  
Interface icons are drawn locally. No remote fonts or artwork are required at runtime.

## 开源许可 · License

本项目代码采用 [MIT 许可证](LICENSE)，允许使用、修改、分发和商业使用，须保留许可证与版权声明。第三方依赖遵循其各自的许可证。

This project's code is available under the [MIT License](LICENSE), allowing use, modification, distribution, and commercial use while retaining the license and copyright notice. Third-party dependencies retain their respective licenses.
