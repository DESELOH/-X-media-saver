"""A native Windows workspace for collecting photos, GIFs and videos."""
from __future__ import annotations

import ctypes
import json
import os
import queue
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlparse

from download_manager import DownloadManager, ROOT, extract_links
from ui_components import BG, BORDER, FONT, GREEN, MUTED, TEXT, Card, ModeCard, RoundButton, icon_image

QUALITY = {"标准 · 480px": "standard", "清晰 · 960px": "clear", "小文件 · 360px": "small"}


def desktop_folder():
    buffer = ctypes.create_unicode_buffer(1024)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buffer) == 0:
        return Path(buffer.value)
    return Path.home() / "Desktop"


def format_size(value):
    return f"{value / 1024 / 1024:.2f} MB" if value >= 1024 * 1024 else f"{value / 1024:.0f} KB"


class GifSaver(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("素材收纳盒 · 照片 / GIF / 视频")
        self.geometry("1220x850")
        self.minsize(1060, 760)
        self.configure(bg=BG)
        try:
            self.iconbitmap(str(ROOT / "GifSaver.ico"))
        except tk.TclError:
            pass
        self.manager = DownloadManager()
        self.active = False
        self.files, self.links, self.log_lines = {}, [], []
        self.counts = {"image":0, "gif":0, "video":0}
        self.folder = tk.StringVar(value=str(desktop_folder() / "GIF动图"))
        self.quality = tk.StringVar(value="标准 · 480px")
        self.keep_video = tk.BooleanVar(value=False)
        self.media_mode = tk.StringVar(value="auto")
        self.status = tk.StringVar(value="准备就绪，粘贴链接即可开始。")
        self.link_count = tk.StringVar(value="支持多条链接")
        self.summary = tk.StringVar(value="照片 0   /   GIF 0   /   视频 0")
        self.selection_detail = tk.StringVar(value="双击已完成的条目即可打开文件。")
        self.mode_hint = tk.StringVar()
        self.started_at, self.stage = 0, "准备就绪"
        self._load_settings()
        self._theme()
        self._build()
        self._mode_changed()
        self._compact = None
        self.bind("<Configure>", self._responsive)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Control-Return>", lambda _: self.start_download())
        self.after(100, self._poll)
        self.after(180, self._show)

    def _show(self):
        self.deiconify()
        self.state("normal")
        user32 = ctypes.windll.user32
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        user32.GetAncestor.restype = ctypes.c_void_p
        handle = user32.GetAncestor(self.winfo_id(), 2)
        user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.ShowWindow(handle, 9)
        user32.ShowWindow(handle, 5)

    def _theme(self):
        self.option_add("*Font", (FONT, 10))
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame",background=BG)
        style.configure("TLabel",background=BG,foreground=TEXT)
        style.configure("TEntry",padding=(9,7),fieldbackground="#F8FAF8",foreground="#466152",
                        bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER)
        style.map("TEntry",bordercolor=[("focus",GREEN)])
        style.configure("TCombobox",padding=(6,5),fieldbackground="#F8FAF8",foreground="#4F675A",
                        background="#EFF3F0",bordercolor=BORDER,arrowcolor="#5E7B67")
        style.map("TCombobox",fieldbackground=[("readonly","#F8FAF8"),("disabled","#F0F3F0")],
                  foreground=[("disabled","#A0ADA4")])
        style.configure("TCheckbutton",background="white",foreground="#63796C")
        style.map("TCheckbutton",background=[("active","white")],foreground=[("disabled","#A0ADA4")])
        style.configure("Treeview",font=(FONT,10),rowheight=38,foreground="#526A5D",background="white",
                        fieldbackground="white",borderwidth=0,lightcolor="white",darkcolor="white")
        style.configure("Treeview.Heading",font=(FONT,9),background="#F5F8F5",foreground="#87968B",
                        padding=(10,9),relief="flat",borderwidth=0)
        style.map("Treeview.Heading",background=[("active","#EFF4EF")])
        style.map("Treeview",background=[("selected","#E6F1E8")],foreground=[("selected",GREEN)])
        style.layout("Treeview",[("Treeview.treearea",{"sticky":"nswe"})])
        style.configure("Vertical.TScrollbar",background="#DBE5DC",troughcolor="white",borderwidth=0,
                        arrowsize=12,arrowcolor="#7F9585")
        style.configure("Horizontal.TProgressbar",troughcolor="#EBF0EB",background=GREEN,
                        lightcolor=GREEN,darkcolor=GREEN,borderwidth=0,thickness=5)

    @staticmethod
    def _label(master,text=None,*,variable=None,color=TEXT,size=10,bold=False,bg="white",**kwargs):
        return tk.Label(master,text=text,textvariable=variable,bg=bg,fg=color,
                        font=(FONT,size,"bold" if bold else "normal"),**kwargs)

    def _build(self):
        self.columnconfigure(1,weight=1)
        self.rowconfigure(0,weight=1)
        dark="#112F29"
        sidebar=tk.Frame(self,bg=dark,width=196)
        sidebar.grid(row=0,column=0,sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.pack_propagate(False)
        brand=tk.Frame(sidebar,bg=dark)
        brand.pack(fill="x",padx=22,pady=(29,6))
        self._logo=icon_image("box",32,"#C9EEA1")
        tk.Label(brand,image=self._logo,bg=dark).pack(side="left",padx=(0,8))
        self._label(brand,"素材收纳盒",size=12,bold=True,color="#F0F6EC",bg=dark).pack(side="left")
        self._label(sidebar,"M E D I A   S A V E R",size=8,color="#6F9383",bg=dark).pack(anchor="w",padx=25)
        tk.Frame(sidebar,bg="#23473B",height=1).pack(fill="x",padx=23,pady=(27,21))
        self._label(sidebar,"工 作 空 间",size=8,color="#698E7B",bg=dark).pack(anchor="w",padx=25,pady=(0,10))
        RoundButton(sidebar,"下载工作台",lambda:self.input.focus_set(),kind="nav",icon="download",
                    width=164,height=43,background=dark).pack(padx=16,fill="x")
        RoundButton(sidebar,"打开下载目录",self.open_folder,kind="dark",icon="folder",
                    width=164,height=40,background=dark).pack(padx=16,pady=(9,0),fill="x")
        RoundButton(sidebar,"查看日志",self.show_log,kind="dark",icon="log",
                    width=164,height=40,background=dark).pack(padx=16,pady=(5,0),fill="x")
        RoundButton(sidebar,"使用指南",self.show_guide,kind="dark",icon="guide",
                    width=164,height=40,background=dark).pack(padx=16,pady=(5,0),fill="x")
        bottom=tk.Frame(sidebar,bg=dark)
        bottom.pack(side="bottom",fill="x",padx=24,pady=26)
        self._label(bottom,"收藏喜欢，也留住灵感。",size=9,color="#B4C9B7",bg=dark).pack(anchor="w",pady=(0,9))
        self._label(bottom,"PHOTO  /  GIF  /  VIDEO",size=8,color="#668B78",bg=dark).pack(anchor="w")
        self._label(bottom,"文件保存在你的电脑",size=8,color="#668B78",bg=dark).pack(anchor="w",pady=(6,0))

        body=self.body=tk.Frame(self,bg=BG)
        body.grid(row=0,column=1,sticky="nsew",padx=24,pady=(20,16))
        body.columnconfigure(0,weight=1)
        body.rowconfigure(3,weight=1)
        heading=self.heading=tk.Frame(body,bg=BG)
        heading.grid(row=0,column=0,sticky="ew",pady=(0,14))
        self._label(heading,"下载工作台",size=20,bold=True,bg=BG).pack(anchor="w")
        self._label(heading,variable=self.mode_hint,size=9,color=MUTED,bg=BG).pack(anchor="w",pady=(4,0))

        link_card=Card(body,padding=14)
        link_card.grid(row=1,column=0,sticky="ew",pady=(0,13))
        content=link_card.inner
        top=tk.Frame(content,bg="white")
        top.pack(fill="x",pady=(0,8))
        self._label(top,"01",color=GREEN,size=10,bold=True).pack(side="left",padx=(0,9))
        self._label(top,"添加链接",size=12,bold=True).pack(side="left")
        self._label(top,variable=self.link_count,size=9,color=MUTED).pack(side="left",padx=12)
        self.paste_button=RoundButton(top,"从剪贴板粘贴",self.paste,icon="paste",width=151,height=32)
        self.paste_button.pack(side="right")
        self.clear_button=RoundButton(top,"清空",self.clear_input,kind="ghost",width=52,height=32)
        self.clear_button.pack(side="right",padx=(0,8))
        self.input=tk.Text(content,height=2,wrap="word",bg="#F7FAF7",fg=TEXT,insertbackground=GREEN,
                           relief="flat",highlightthickness=1,highlightbackground=BORDER,
                           highlightcolor=GREEN,padx=12,pady=10,font=(FONT,10),undo=True)
        self.input.pack(fill="x")
        self.placeholder=self._label(self.input,"粘贴 X / Twitter 帖子、图片或视频链接…\n多条链接可换行输入，也可以直接粘贴分享文案。",
                                     color="#97A79A",bg="#F7FAF7",size=10,justify="left",anchor="nw")
        self.placeholder.place(x=10,y=9)
        self.placeholder.bind("<Button-1>",lambda _:self.input.focus_set())
        self.input.bind("<<Modified>>",self._input_changed)
        self._label(content,"整条帖子保存全部媒体 · 带 /photo/2 或 /video/2 的链接只保存指定项",
                    size=9,color=MUTED).pack(anchor="w",pady=(8,0))

        options_card=Card(body,padding=14)
        options_card.grid(row=2,column=0,sticky="ew",pady=(0,13))
        options=options_card.inner
        caption=tk.Frame(options,bg="white")
        caption.pack(fill="x",pady=(0,9))
        self._label(caption,"02",color=GREEN,bold=True).pack(side="left",padx=(0,9))
        self._label(caption,"保存设置",size=12,bold=True).pack(side="left")
        self._label(caption,"原视频保留声音与下载画质",size=9,color=MUTED).pack(side="right")
        modes=tk.Frame(options,bg="white")
        modes.pack(fill="x")
        self.mode_cards=[]
        for i,(value,title,subtitle,icon) in enumerate([
            ("auto","智能保存","照片 · GIF · 视频自动分类","spark"),
            ("video","原视频","视频保留声音与下载画质","video"),
            ("gif","转为 GIF","把视频转换为循环动图","gif")]):
            modes.columnconfigure(i,weight=1,uniform="mode")
            widget=ModeCard(modes,self.media_mode,value,title,subtitle,icon,self._mode_changed)
            widget.grid(row=0,column=i,sticky="ew",padx=(0 if i==0 else 8,0))
            self.mode_cards.append(widget)
        extras=tk.Frame(options,bg="white")
        extras.pack(fill="x",pady=(9,9))
        self._label(extras,"GIF 画质",size=9,color="#677E6E").pack(side="left",padx=(0,9))
        self.quality_box=ttk.Combobox(extras,values=list(QUALITY),textvariable=self.quality,state="readonly",width=15)
        self.quality_box.pack(side="left")
        self.keep_box=ttk.Checkbutton(extras,text="转换 GIF 时保留视频",variable=self.keep_video)
        self.keep_box.pack(side="left",padx=(15,0))
        tk.Frame(options,bg="#EEF2ED",height=1).pack(fill="x",pady=(0,9))
        folder=tk.Frame(options,bg="white")
        folder.pack(fill="x")
        self._label(folder,"保存到",size=9,color="#677E6E").pack(side="left",padx=(0,10))
        self.browse_button=RoundButton(folder,"选择目录",self.browse,icon="folder",width=106,height=33)
        self.browse_button.pack(side="right",padx=(9,0))
        self.folder_entry=ttk.Entry(folder,textvariable=self.folder,font=(FONT,9))
        self.folder_entry.pack(side="left",fill="x",expand=True)

        result_card=Card(body,padding=14)
        self.cards=[link_card,options_card,result_card]
        result_card.grid(row=3,column=0,sticky="nsew")
        results=result_card.inner
        results.columnconfigure(0,weight=1)
        results.rowconfigure(1,weight=1)
        result_top=tk.Frame(results,bg="white")
        result_top.grid(row=0,column=0,sticky="ew",pady=(0,9))
        self._label(result_top,"03",color=GREEN,bold=True).pack(side="left",padx=(0,9))
        self._label(result_top,"保存列表",size=12,bold=True).pack(side="left")
        self._label(result_top,variable=self.summary,color=MUTED,size=9).pack(side="left",padx=13)
        self.open_button=RoundButton(result_top,"打开文件",self.open_selected,kind="ghost",width=78,height=30)
        self.open_button.pack(side="right")
        listing=tk.Frame(results,bg="white")
        listing.grid(row=1,column=0,sticky="nsew")
        listing.rowconfigure(0,weight=1)
        listing.columnconfigure(0,weight=1)
        self.table=ttk.Treeview(listing,columns=("url","kind","state","file","size"),
                               displaycolumns=("file","kind","state","size"),show="headings",height=2,selectmode="browse")
        for key,name,width,stretch in [("file","名称",360,True),("kind","类型",75,False),
                                        ("state","状态",112,False),("size","大小",85,False)]:
            self.table.heading(key,text=name,anchor="w")
            self.table.column(key,width=width,minwidth=55,stretch=stretch,anchor="w")
        self.table.grid(row=0,column=0,sticky="nsew")
        scroll=ttk.Scrollbar(listing,command=self.table.yview)
        scroll.grid(row=0,column=1,sticky="ns")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.tag_configure("done",foreground=GREEN)
        self.table.tag_configure("error",foreground="#BD5E4D")
        self.table.tag_configure("group",foreground="#7C9082")
        self.table.bind("<Double-1>",lambda _:self.open_selected())
        self.table.bind("<<TreeviewSelect>>",self._selection_changed)
        self.empty_state=self._label(listing,"还没有保存记录\n把喜欢的内容链接粘贴到上面吧。",color="#9AA99D",size=10,justify="center")
        self.empty_state.place(relx=.5,rely=.65,anchor="center")
        self.detail_label=self._label(results,variable=self.selection_detail,size=9,color=MUTED,anchor="w")
        self.detail_label.grid(row=2,column=0,sticky="ew",pady=(7,0))
        actions=tk.Frame(body,bg=BG)
        actions.grid(row=4,column=0,sticky="ew",pady=(13,0))
        self.start_button=RoundButton(actions,"开始保存",self.start_download,kind="primary",icon="download",width=144,height=42,background=BG)
        self.start_button.pack(side="right")
        self.stop_button=RoundButton(actions,"停止任务",self.stop,icon="stop",width=110,height=42,background=BG)
        self.stop_button.pack(side="right",padx=(0,8))
        self.stop_button.configure(state="disabled")
        self.status_label=self._label(actions,variable=self.status,size=9,color="#617B68",bg=BG,anchor="w")
        self.status_label.pack(side="left",fill="x",expand=True,padx=(2,15))
        self.progress=ttk.Progressbar(body,mode="determinate",maximum=100)
        self.progress.grid(row=5,column=0,sticky="ew",pady=(10,0))

    def _responsive(self,event):
        if event.widget is not self:
            return
        compact=event.height<820
        if compact==self._compact:
            return
        self._compact=compact
        self.input.configure(height=1 if compact else 2)
        for card in self.cards:
            card.inner.pack_configure(pady=8 if compact else 14)
        self.heading.grid_configure(pady=(0,8 if compact else 14))
        for card in self.mode_cards:
            card.configure(height=56 if compact else 62)
        self.placeholder.configure(text="粘贴帖子、图片或视频链接，多条链接可换行输入。" if compact else
                                   "粘贴 X / Twitter 帖子、图片或视频链接…\n多条链接可换行输入，也可以直接粘贴分享文案。")

    def _input_changed(self,event=None):
        if not self.input.edit_modified(): return
        self.input.edit_modified(False)
        text=self.input.get("1.0","end").strip()
        if text:
            self.placeholder.place_forget()
            try:
                count=len(extract_links(text))
                self.link_count.set(f"已识别 {count} 条链接")
            except ValueError:
                self.link_count.set("等待有效链接")
        else:
            self.placeholder.place(x=10,y=9)
            self.link_count.set("支持多条链接")

    def clear_input(self):
        self.input.delete("1.0","end")
        self.input.focus_set()

    def _mode_changed(self):
        mode=self.media_mode.get()
        self.mode_hint.set({
            "auto":"照片与现有 GIF 保留原文件；X 动图转 GIF，普通视频保存原视频。",
            "video":"视频和 X 动图保存为视频；普通照片与现有 GIF 仍保留原文件。",
            "gif":"视频转换为循环 GIF；普通照片与现有 GIF 保留原文件。"}[mode])
        enabled=not self.active and mode!="video"
        self.quality_box.configure(state="readonly" if enabled else "disabled")
        self.keep_box.configure(state="normal" if enabled else "disabled")

    def _selection_changed(self,event=None):
        selected=self.table.selection()
        if selected:
            url=self.table.set(selected[0],"url")
            self.selection_detail.set(url if len(url)<105 else url[:102]+"…")

    def show_guide(self):
        window=tk.Toplevel(self)
        window.title("使用指南 · 素材收纳盒")
        window.geometry("650x460")
        window.configure(bg=BG)
        window.transient(self)
        frame=Card(window,padding=24)
        frame.pack(fill="both",expand=True,padx=18,pady=18)
        self._label(frame.inner,"三步收好喜欢的内容",size=17,bold=True).pack(anchor="w",pady=(0,20))
        for title,detail in [
            ("1. 粘贴链接","支持帖子、图片和视频直链；多条链接可以一起粘贴。"),
            ("2. 选择保存方式","智能保存按类型处理；原视频保留视频；转为 GIF 生成动图。"),
            ("3. 点击开始保存","完成后双击文件打开。停止任务会保留已经保存的内容。")]:
            self._label(frame.inner,title,size=11,bold=True).pack(anchor="w",pady=(5,4))
            self._label(frame.inner,detail,size=10,color=MUTED,wraplength=550,justify="left").pack(anchor="w",pady=(0,12))
        self._label(frame.inner,"X / Twitter 内容需要当前网络可访问其媒体服务器。",size=9,color=MUTED).pack(anchor="w",pady=(13,0))

    def _load_settings(self):
        try:
            data = json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))
            self.folder.set(data.get("folder") or self.folder.get())
            if data.get("quality") in QUALITY:
                self.quality.set(data["quality"])
            self.keep_video.set(bool(data.get("keep_video")))
            if data.get("media_mode") in {"auto", "gif", "video"}:
                self.media_mode.set(data["media_mode"])
        except (OSError, ValueError):
            pass

    def _save_settings(self):
        data = {"folder": self.folder.get(), "quality": self.quality.get(), "keep_video": self.keep_video.get(), "media_mode": self.media_mode.get()}
        try:
            (ROOT / "settings.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def paste(self):
        try:
            text = self.clipboard_get()
        except tk.TclError:
            self.status.set("剪贴板里没有可粘贴的文字。")
            return
        self.input.delete("1.0", "end")
        self.input.insert("1.0", text)

    def browse(self):
        folder = filedialog.askdirectory(parent=self, title="选择素材保存目录", initialdir=self.folder.get())
        if folder:
            self.folder.set(folder)
            self._save_settings()

    def open_folder(self):
        try:
            directory = Path(self.folder.get()).expanduser()
            directory.mkdir(parents=True, exist_ok=True)
            os.startfile(directory)
        except OSError as error:
            messagebox.showerror("无法打开目录", str(error), parent=self)

    def _set_active(self, active):
        self.start_button.configure(state="disabled" if active else "normal")
        self.stop_button.configure(state="normal" if active else "disabled")
        for widget in (self.paste_button, self.clear_button, self.browse_button, self.folder_entry, self.keep_box):
            widget.configure(state="disabled" if active else "normal")
        for card in self.mode_cards:
            card.set_enabled(not active)
        self._mode_changed()
        self.input.configure(state="disabled" if active else "normal")

    def start_download(self):
        if self.active:
            return
        try:
            links = extract_links(self.input.get("1.0", "end"))
            if not self.folder.get().strip():
                raise ValueError("请先选择保存目录。")
            self.manager.start(links, self.folder.get(), QUALITY[self.quality.get()], self.keep_video.get(), mode=self.media_mode.get())
        except (ValueError, OSError) as error:
            messagebox.showerror("无法开始", str(error), parent=self)
            return
        self.links = links
        self.files.clear()
        self.counts = {"image":0, "gif":0, "video":0}
        self.summary.set("照片 0   /   GIF 0   /   视频 0")
        self.empty_state.place_forget()
        self.selection_detail.set("双击已完成的条目即可打开文件。")
        self.log_lines.clear()
        self.table.delete(*self.table.get_children())
        for index, url in enumerate(links):
            self.table.insert("", "end", iid=str(index), values=(url, "—", "等待中", f"链接 {index + 1:02d} · {urlparse(url).hostname}", "—"))
        self.active = True
        self.stage = "识别链接"
        self.started_at = time.monotonic()
        self._set_active(True)
        self._save_settings()

    def stop(self):
        if self.active:
            self.stage = "正在停止"
            self.manager.stop()
            self.stop_button.configure(state="disabled")

    def _media_rows(self, event):
        parent = str(event["index"])
        total = event["media_total"]
        if total <= 1 or self.table.exists(parent + ":1"):
            return
        self.table.set(parent, "state", f"共 {total} 项")
        for number in range(1, total + 1):
            self.table.insert("", self.table.index(parent) + number, iid=f"{parent}:{number}",
                              values=(self.links[event['index']], "—", "等待中", f"    第 {number} 项媒体", "—"))
        self.table.item(parent,tags=("group",))
        self.table.set(parent,"kind","多项")
        self.table.set(parent,"file",f"链接 {event['index']+1:02d} · 共 {total} 项媒体")

    @staticmethod
    def _event_row(event):
        parent = str(event.get("index", 0))
        if event.get("media_total", 1) > 1:
            return f"{parent}:{event['media_index']}"
        return parent

    def _poll(self):
        try:
            for _ in range(250):
                event = self.manager.events.get_nowait()
                kind = event["type"]
                index = self._event_row(event)
                if kind == "job":
                    self.stage = f"第 {event['index'] + 1} / {event['total']} 条 · 识别链接"
                    self.table.set(index, "state", "识别中")
                elif kind == "media":
                    self._media_rows(event)
                    self.table.set(index, "state", "识别中")
                elif kind == "media_group_done":
                    if event["total"] > 1:
                        self.table.set(index, "state", f"已保存 {event['success']}/{event['total']}")
                        if event["success"] < event["total"]:
                            self.table.item(index, tags=("error",))
                elif kind == "progress":
                    item = f" · 第 {event['media_index']}/{event['media_total']} 项" if event.get("media_total", 1) > 1 else ""
                    self.stage = f"第 {event.get('index', 0) + 1} / {len(self.links)} 条{item} · {event['stage']}"
                    self.table.set(index, "state", event["stage"])
                    if event.get("progress") is None:
                        if self.progress["mode"] != "indeterminate":
                            self.progress.configure(mode="indeterminate")
                            self.progress.start(12)
                    else:
                        self.progress.stop()
                        self.progress.configure(mode="determinate", value=max(0, min(100, event["progress"] * 100)))
                elif kind == "log":
                    self.log_lines.append(event["text"])
                elif kind == "error":
                    self.table.set(index, "state", "保存失败")
                    self.table.item(index, tags=("error",))
                    item = f" 第 {event['media_number']} 项" if "media_number" in event else ""
                    self.log_lines.append(f"链接 {event.get('index', 0) + 1}{item}：{event['message']}")
                    self.table.set(index, "file", event["message"])
                    self.log_lines.append("来源："+self.links[event.get("index",0)] if self.links else "")
                elif kind == "done":
                    self.files[index] = event["path"]
                    original = self.table.set(index, "url")
                    media_kind=event.get("media_kind") or ("gif" if "GIF" in event["media_type"] else "image")
                    self.counts[media_kind] = self.counts.get(media_kind,0)+1
                    label={"image":"照片", "gif":"GIF", "video":"视频"}.get(media_kind,"文件")
                    self.table.item(index, values=(original,label,"已保存",Path(event["path"]).name,
                                                   format_size(event["size"])), tags=("done",))
                    self.summary.set(f"照片 {self.counts['image']}   /   GIF {self.counts['gif']}   /   视频 {self.counts['video']}")
                    size=f"{event.get('width',0)}×{event.get('height',0)}" if event.get('width') else "原文件"
                    self.log_lines.append(f"已保存{label} · {size}：{event['path']}")
                    if event.get("video"):
                        self.log_lines.append(f"同时保留视频：{event['video']}")
                        video=Path(event["video"])
                        companion=index+":video"
                        self.files[companion]=str(video)
                        self.counts["video"]+=1
                        self.table.insert("",self.table.index(index)+1,iid=companion,
                                          values=(original,"视频","已保存",video.name,format_size(video.stat().st_size)),tags=("done",))
                        self.summary.set(f"照片 {self.counts['image']}   /   GIF {self.counts['gif']}   /   视频 {self.counts['video']}")
                elif kind == "batch_done":
                    self.active = False
                    self._set_active(False)
                    self.progress.stop()
                    self.progress.configure(mode="determinate", value=0 if event["cancelled"] else 100)
                    if event["cancelled"]:
                        for row in self.table.get_children():
                            if row not in self.files and self.table.set(row,"state")!="保存失败" and not self.table.set(row,"state").startswith("已保存"):
                                self.table.set(row, "state", "已停止")
                    seconds = int(time.monotonic() - self.started_at)
                    failures = f" · 失败 {event['failures']} 项" if event.get("failures") else ""
                    self.status.set(f"{'已停止' if event['cancelled'] else '处理结束'} · 已保存 {event.get('files_saved', len(self.files))} 个文件{failures} · 用时 {seconds} 秒")
        except queue.Empty:
            pass
        if self.active:
            self.status.set(f"{self.stage} · 用时 {int(time.monotonic() - self.started_at)} 秒")
        self.after(80, self._poll)

    def open_selected(self):
        selection = self.table.selection()
        if not selection:
            self.status.set("先在保存列表中选中一个文件。")
            return
        path = self.files.get(selection[0])
        if not path:
            group = [saved for key, saved in self.files.items() if key.startswith(selection[0] + ":")]
            if group:
                try:
                    os.startfile(Path(group[0]).parent)
                except OSError as error:
                    messagebox.showerror("无法打开目录", str(error), parent=self)
                return
        if path and Path(path).is_file():
            try:
                os.startfile(path)
            except OSError as error:
                messagebox.showerror("无法打开文件", str(error), parent=self)
        else:
            self.status.set("这一条链接还没有成功保存，请查看详细日志。")

    def show_log(self):
        window = tk.Toplevel(self)
        window.title("处理日志 · 素材收纳盒")
        window.geometry("830x450")
        window.transient(self)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        text = tk.Text(frame, wrap="word", bg="#f6f8fb", fg="#465f76", relief="flat", padx=12, pady=10)
        text.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(frame, command=text.yview)
        scroll.pack(side="right", fill="y")
        text.configure(yscrollcommand=scroll.set)
        text.insert("1.0", "\n".join(self.log_lines) or "暂时没有详细日志。")
        text.configure(state="disabled")

    def _close(self):
        self.manager.stop()
        if self.manager.thread:
            self.manager.thread.join(timeout=2)
        self._save_settings()
        self.destroy()


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    GifSaver().mainloop()
