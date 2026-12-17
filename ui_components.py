"""Small, locally drawn components for the media saver desktop interface."""
from __future__ import annotations

import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

BG = "#F3F5F4"
TEXT = "#18332E"
MUTED = "#7B8A85"
GREEN = "#20755D"
BORDER = "#E3E9E5"
FONT = "Microsoft YaHei UI"


def rounded(canvas, box, radius=14, **options):
    x1, y1, x2, y2 = box
    points = [x1+radius, y1, x2-radius, y1, x2, y1, x2, y1+radius,
              x2, y2-radius, x2, y2, x2-radius, y2, x1+radius, y2,
              x1, y2, x1, y2-radius, x1, y1+radius, x1, y1]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **options)


def icon_image(name, size=22, color=GREEN, background=None):
    scale = 4
    image = Image.new("RGBA", (size*scale, size*scale), background or (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    unit = size*scale/24
    def line(points, width=1.8, fill=color):
        draw.line([(round(x*unit), round(y*unit)) for x,y in points], fill=fill,
                  width=max(1, round(width*unit)), joint="curve")
    def rect(box, radius=2, fill=None, outline=color, width=1.7):
        draw.rounded_rectangle([round(v*unit) for v in box], round(radius*unit),
                               fill=fill, outline=outline, width=round(width*unit))
    if name in {"download", "workbench"}:
        line([(12,3),(12,15)]); line([(7,10),(12,15),(17,10)])
        line([(4,15),(4,20),(20,20),(20,15)])
    elif name == "folder":
        line([(3,8),(3,5),(10,5),(12,8),(21,8),(21,19),(3,19),(3,8)])
    elif name == "link":
        line([(9,15),(6,18),(3,15),(3,12),(8,7),(11,7),(14,10)])
        line([(10,14),(13,17),(16,17),(21,12),(21,9),(18,6),(15,9)])
        line([(8,16),(16,8)])
    elif name == "paste":
        rect((6,5,20,21)); rect((3,2,15,17), outline=color)
        rect((7,1,12,5),radius=1,fill=color)
    elif name == "video":
        rect((3,5,21,19),radius=3)
        draw.polygon([(10*unit,8*unit),(10*unit,16*unit),(16*unit,12*unit)],fill=color)
    elif name == "gif":
        rect((3,4,18,18),radius=3)
        line([(7,21),(21,21),(21,8)])
        line([(7,10),(9,8),(12,10),(9,13),(7,10)],width=1.6)
    elif name == "spark":
        draw.polygon([(12*unit,2*unit),(15*unit,9*unit),(22*unit,12*unit),
                      (15*unit,15*unit),(12*unit,22*unit),(9*unit,15*unit),
                      (2*unit,12*unit),(9*unit,9*unit)],fill=color)
    elif name in {"log", "guide"}:
        rect((4,3,20,21),radius=2)
        for y in (8,12,16): line([(8,y),(16,y)],width=1.6)
    elif name == "stop":
        rect((6,6,18,18),radius=2,fill=color)
    elif name == "arrow":
        line([(4,12),(20,12)]); line([(14,6),(20,12),(14,18)])
    elif name == "check":
        line([(5,12),(10,17),(19,7)],width=2.3)
    elif name == "image":
        rect((3,4,21,20),radius=3)
        draw.ellipse((6*unit,7*unit,10*unit,11*unit),fill=color)
        line([(4,18),(11,12),(15,15),(18,12),(21,15)],width=1.5)
    elif name == "box":
        line([(3,7),(12,3),(21,7),(21,18),(12,22),(3,18),(3,7),(12,11),(21,7)])
        line([(12,11),(12,22)])
    return ImageTk.PhotoImage(image.resize((size,size),Image.Resampling.LANCZOS))


class RoundButton(tk.Canvas):
    def __init__(self, master, text, command, *, kind="secondary", icon=None,
                 width=120, height=36, background="white", **kwargs):
        super().__init__(master, width=width, height=height, bg=background,
                         highlightthickness=0, bd=0, takefocus=1, cursor="hand2", **kwargs)
        self.label, self.command, self.kind, self.icon_name = text, command, kind, icon
        self._state, self.hover, self.focused = "normal", False, False
        self.bind("<Configure>", lambda _: self._draw())
        self.bind("<Enter>", lambda _: self._hover(True))
        self.bind("<Leave>", lambda _: self._hover(False))
        self.bind("<FocusIn>", lambda _: self._focus(True))
        self.bind("<FocusOut>", lambda _: self._focus(False))
        self.bind("<ButtonRelease-1>", lambda _: self.invoke())
        self.bind("<Return>", lambda _: self.invoke())
        self.bind("<space>", lambda _: self.invoke())
        self._draw()

    def _hover(self, value):
        self.hover = value
        self._draw()

    def _focus(self, value):
        self.focused = value
        self._draw()

    def configure(self, cnf=None, **kwargs):
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            super().configure(cursor="hand2" if self._state != "disabled" else "")
        if "text" in kwargs:
            self.label = kwargs.pop("text")
        result = super().configure(cnf, **kwargs) if cnf or kwargs else None
        self._draw()
        return result

    config = configure

    def invoke(self):
        if self._state != "disabled":
            return self.command()

    def _draw(self):
        self.delete("all")
        disabled = self._state == "disabled"
        if self.kind == "primary":
            fill = "#B5C9BE" if disabled else "#185A48" if self.hover else GREEN
            color, border = "white", fill
        elif self.kind == "nav":
            fill = "#254C42" if self.hover else "#193F35"
            color, border = "#D6F1C5", fill
        elif self.kind == "dark":
            fill = "#193F35" if self.hover else "#112F29"
            color, border = "#8FAEA1" if disabled else "#C6D6CD", fill
        elif self.kind == "ghost":
            fill = "#F1F5F2" if self.hover else self["bg"]
            color, border = MUTED if disabled else "#5C756A", fill
        else:
            fill = "#EAF1ED" if self.hover else "#F7F9F7"
            color, border = "#A9B5AE" if disabled else "#486659", "#E2E9E3"
        width = self.winfo_width() if self.winfo_width()>1 else int(self.cget("width"))
        height = self.winfo_height() if self.winfo_height()>1 else int(self.cget("height"))
        rounded(self, (1,1,width-1,height-1), 9, fill=fill,
                outline=GREEN if self.focused and not disabled else border)
        if self.icon_name:
            self._icon = icon_image(self.icon_name,18,color)
            self.create_image(19,height/2,image=self._icon)
            self.create_text(34,height/2,text=self.label,anchor="w",fill=color,
                             font=(FONT,10,"bold" if self.kind=="primary" else "normal"))
        else:
            self.create_text(width/2,height/2,text=self.label,fill=color,
                             font=(FONT,10,"bold" if self.kind=="primary" else "normal"))


class Card(tk.Frame):
    def __init__(self, master, padding=18, **kwargs):
        super().__init__(master,bg=BG,**kwargs)
        self.back = tk.Canvas(self,bg=BG,bd=0,highlightthickness=0)
        self.back.place(x=0,y=0,relwidth=1,relheight=1)
        self.inner = tk.Frame(self,bg="white")
        self.inner.pack(fill="both",expand=True,padx=padding,pady=padding)
        self.bind("<Configure>",self._draw)

    def _draw(self,event):
        self.back.delete("all")
        rounded(self.back,(1,1,event.width-1,event.height-1),15,fill="white",outline=BORDER)


class ModeCard(tk.Canvas):
    def __init__(self, master, variable, value, title, subtitle, icon, on_change):
        super().__init__(master,height=62,width=200,bg="white",highlightthickness=0,
                         bd=0,cursor="hand2",takefocus=1)
        self.variable,self.value,self.title,self.subtitle = variable,value,title,subtitle
        self.icon_name,self.on_change,self._state = icon,on_change,"normal"
        self.bind("<Configure>",lambda _:self._draw())
        self.bind("<ButtonRelease-1>",lambda _:self.invoke())
        self.bind("<space>",lambda _:self.invoke())
        self.bind("<Return>",lambda _:self.invoke())
        self.bind("<FocusIn>",lambda _:self._draw())
        self.bind("<FocusOut>",lambda _:self._draw())
        variable.trace_add("write",lambda *_:self._draw())

    def invoke(self):
        if self._state != "disabled":
            self.variable.set(self.value)
            self.on_change()

    def set_enabled(self, enabled):
        self._state = "normal" if enabled else "disabled"
        self.configure(cursor="hand2" if enabled else "")
        self._draw()

    def _draw(self):
        self.delete("all")
        width,height = self.winfo_width(),self.winfo_height()
        if width < 10: return
        selected = self.variable.get() == self.value
        color = GREEN if selected else "#8D9C93"
        rounded(self,(1,1,width-1,height-1),10,
                fill="#EFF6F0" if selected else "#FAFBFA",
                outline=GREEN if selected or self.focus_get()==self else BORDER,
                width=1.5 if selected else 1)
        self._icon = icon_image(self.icon_name,23,color)
        self.create_image(25,27,image=self._icon)
        self.create_text(46,23,text=self.title,anchor="w",fill=TEXT,font=(FONT,10,"bold"))
        self.create_text(46,45,text=self.subtitle,anchor="w",fill=MUTED,font=(FONT,9))
        self.create_oval(width-25,17,width-14,28,fill=GREEN if selected else "white",outline=color)
        if selected:
            self.create_oval(width-22,20,width-17,25,fill="white",outline="white")
