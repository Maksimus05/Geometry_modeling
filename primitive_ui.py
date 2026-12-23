"""Drawing tools and property controls for the scene."""

import math
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from geometry import Point
from primitives import Arc, Circle, Ellipse, Polygon, Primitive, Rectangle, Spline
from primitives import angle, circumcenter, distance, midpoint
from shapes import SegmentShape
from snapping import nearest_snap


# LAB4: ПАНЕЛЬ РИСОВАНИЯ — инструменты и варианты построения.
TOOLS = (
    ("●", Circle, (("Центр и радиус", 2), ("Центр и диаметр", 2), ("Две точки диаметра", 2), ("Три точки", 3))),
    ("◠", Arc, (("Три точки", 3), ("Центр, начало и конец", 3))),
    ("□", Rectangle, (("Два угла", 2), ("Угол и размеры", 1), ("Центр и размеры", 1),
                      ("Два угла и фаска", 2), ("Два угла и скругление", 2))),
    ("⬭", Ellipse, (("Центр и две полуоси", 3),)),
    ("⬡", Polygon, (("Центр и радиус", 2),)),
    ("∿", Spline, (("Контрольные точки", 0),)),
)


# LAB4: ПОСТРОЕНИЕ — преобразование точек и чисел в параметры фигуры.
def build_shape(cls, mode, points, extra, style_id):
    p = points[0]
    d = {"x": p.x, "y": p.y}
    # LAB4: ПОСТРОЕНИЕ СПЛАЙНА — передаём модели все собранные точки по порядку.
    if cls is Spline:
        return cls.from_points(points, style_id)
    # LAB4: ПОСТРОЕНИЕ ОКРУЖНОСТИ — режим определяет, как получить центр и радиус.
    if cls is Circle:
        if mode == 2:
            c = midpoint(*points)
            d.update(x=c.x, y=c.y, r=distance(c,p))
        elif mode == 3:
            c = circumcenter(*points)
            d.update(x=c.x, y=c.y, r=distance(c,p))
        else:
            d["r"] = distance(*points)/(2 if mode == 1 else 1)
    # LAB4: ПОСТРОЕНИЕ ДУГИ — вычисляем центр, радиус и углы по выбранному режиму.
    elif cls is Arc:
        c = circumcenter(*points) if mode == 0 else p
        start = angle(c, points[0 if mode == 0 else 1])
        end = angle(c, points[2])
        sweep = (end-start) % 360
        # LAB4: НАПРАВЛЕНИЕ ДУГИ — меняем обход, если вторая точка вне положительного обхода.
        if mode == 0 and (angle(c,points[1])-start) % 360 > sweep:
            sweep -= 360
        d.update(x=c.x, y=c.y, r=distance(c,points[0 if mode == 0 else 1]),
                 start=start, end=start+sweep)
    # LAB4: ПОСТРОЕНИЕ ПРЯМОУГОЛЬНИКА — приводим ввод к центру, размерам и обработке углов.
    elif cls is Rectangle:
        if mode in (1,2):
            w,h = extra
            c = Point(p.x+w/2,p.y+h/2) if mode == 1 else p
        else:
            q = points[1]
            c,w,h = midpoint(p,q),abs(q.x-p.x),abs(q.y-p.y)
        d.update(x=c.x,y=c.y,w=w,h=h,chamfer=extra[0] if mode == 3 else 0,
                 rounding=extra[0] if mode == 4 else 0)
    # LAB4: ПОСТРОЕНИЕ ЭЛЛИПСА — первая полуось задаёт поворот, вторая вычисляется проекцией.
    elif cls is Ellipse:
        q,s = points[1:]
        rotation = angle(p,q)
        t = math.radians(rotation)
        d.update(a=distance(p,q), b=abs(-(s.x-p.x)*math.sin(t)+(s.y-p.y)*math.cos(t)),
                 rotation=rotation)
    # LAB4: ПОСТРОЕНИЕ МНОГОУГОЛЬНИКА — второй клик задаёт радиус и поворот.
    elif cls is Polygon:
        d.update(r=distance(*points), sides=extra[0], outer=extra[1], rotation=angle(*points))
    return cls(d, style_id)


class PrimitiveTools:
    def build_primitive_tools(self, parent):
        bar = ttk.Frame(parent, padding=(12, 3))
        bar.pack(fill=tk.X)
        ttk.Button(bar, text="╱ Отрезок", command=self.start_segment).pack(side=tk.LEFT)
        for icon, cls, modes in TOOLS:
            button = ttk.Menubutton(bar, text=f"{icon} {cls.label}")
            menu = tk.Menu(button, tearoff=False)
            for mode,(label,count) in enumerate(modes):
                menu.add_command(label=label, command=lambda c=cls,m=mode,n=count: self.begin_shape(c,m,n))
            menu.add_separator()
            menu.add_command(label="Точный ввод параметров", command=lambda c=cls: self.shape_dialog(c))
            if cls is Arc:
                menu.add_command(label="Центр, радиус и углы",command=lambda: self.shape_dialog(Arc))
            if cls is Circle:
                menu.add_command(label="Центр и числовой диаметр",command=lambda: self.shape_dialog(Circle, use_diameter=True))
            button.configure(menu=menu)
            button.pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="Готово", command=self.finish_shape).pack(side=tk.LEFT, padx=4)
        self.snaps_enabled = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Привязки", variable=self.snaps_enabled).pack(side=tk.RIGHT)
        self.tool_status = tk.StringVar()
        ttk.Label(parent, textvariable=self.tool_status).pack(fill=tk.X)
        self.shape_tool = None
        self.shape_points = []
        self.bind("<Escape>", lambda _e: self.cancel_shape())

    # LAB4: ОТМЕНА ПОСТРОЕНИЯ — очищаем собранные точки и подсказки на холсте.
    def cancel_shape(self):
        self.shape_tool = None
        self.shape_points = []
        self.tool_status.set("")
        self.canvas.set_spline_preview(())
        self.canvas.delete("snap_hint")

    # LAB4: АКТИВНЫЙ ИНСТРУМЕНТ — запоминаем класс, вариант построения и число кликов.
    def begin_shape(self, cls, mode, count):
        self.cancel_shape()
        self._awaiting = 0
        self.shape_tool = cls, mode, count
        self.tool_status.set(f"{cls.label} · {TOOLS_BY_CLASS[cls][mode][0]} · Точка 1")

    # LAB4: СБОР ТОЧЕК — завершаем фиксированные режимы по числу кликов, для сплайна показываем предпросмотр.
    def shape_click(self, point):
        if self.shape_tool is None:
            return False
        self.shape_points.append(point)
        cls, mode, count = self.shape_tool
        if (count and len(self.shape_points) == count) or len(self.shape_points) == 200:
            self.finish_shape()
        else:
            if cls is Spline:
                self.canvas.set_spline_preview(self.shape_points)
            else:
                self.canvas.set_preview(point)
            self.tool_status.set(f"{cls.label} · Точка {len(self.shape_points)+1}")
        return True

    # LAB4: ЗАВЕРШЕНИЕ ПОСТРОЕНИЯ — запрос размеров и создание фигуры.
    def finish_shape(self):
        if self.shape_tool is None:
            return
        cls, mode, count = self.shape_tool
        if len(self.shape_points) < (count or 2):
            return
        extra = []
        labels = ()
        if cls is Rectangle:
            labels = {1:("Ширина","Высота"),2:("Ширина","Высота"),
                      3:("Размер фаски",),4:("Радиус скругления",)}.get(mode, ())
        if cls is Polygon:
            labels = ("Количество углов", "Вписанный 0 / описанный 1")
        for label in labels:
            value = simpledialog.askfloat(cls.label,label,parent=self)
            if value is None:
                self.cancel_shape()
                return
            extra.append(value)
        try:
            shape = build_shape(cls,mode,self.shape_points,extra,self.current_style)
        except ValueError as exc:
            messagebox.showerror(cls.label,str(exc),parent=self)
            self.cancel_shape()
            return
        self.cancel_shape()
        self.store_shape(shape)

    # LAB4: СЦЕНА — добавление или замена фигуры в общем списке.
    def store_shape(self, shape, index=None):
        if index is None:
            self._objects.append(shape)
            index = len(self._objects)-1
        else:
            self._objects[index] = shape
        self._selected_index = index
        self._awaiting = 0
        self._p1 = self._p2 = None
        self._clear_entries()
        self.canvas.set_objects(self._objects)
        self._refresh_segment_editor()
        self._update_info()

    # LAB4: ПАНЕЛЬ СВОЙСТВ — точный ввод, диаметр и список точек сплайна.
    def shape_dialog(self, cls, index=None, use_diameter=False):
        shape = self._objects[index] if index is not None else None
        dialog = tk.Toplevel(self)
        dialog.title(cls.label)
        dialog.transient(self)
        dialog.grab_set()
        frame = ttk.Frame(dialog,padding=12)
        frame.pack(fill=tk.BOTH, expand=True)
        entries = {}
        spline_text = None
        diameter = None
        if cls is Spline:
            ttk.Label(frame,text="X Y · одна точка на строку").pack(anchor="w")
            spline_text = tk.Text(frame,width=34,height=9)
            spline_text.pack(fill=tk.BOTH,expand=True)
            if shape:
                spline_text.insert("1.0","\n".join(f"{p.x:g} {p.y:g}" for p in shape.handles()))
        else:
            defaults = {"x":0,"y":0,"r":3,"w":6,"h":4,"a":3,"b":2,"chamfer":0,
                        "rounding":0,"rotation":0,"start":0,"end":90,"sides":5,"outer":0}
            # LAB4: ПОЛЯ СВОЙСТВ — берём список параметров из fields выбранного класса.
            for row,(key,label) in enumerate(cls.fields):
                ttk.Label(frame,text=label).grid(row=row,column=0,sticky="w",padx=(0,8),pady=2)
                field = ttk.Entry(frame,width=18)
                field.grid(row=row,column=1)
                field.insert(0,str(shape.data[key] if shape else defaults[key]))
                entries[key] = field
            if cls is Circle:
                diameter = tk.BooleanVar(dialog)
                # LAB4: ВВОД ДИАМЕТРА — пересчитываем отображаемое значение при переключении режима.
                def switch():
                    try:
                        value = float(entries["r"].get().replace(",","."))
                    except ValueError:
                        return
                    entries["r"].delete(0,tk.END)
                    entries["r"].insert(0,f"{value*(2 if diameter.get() else .5):g}")
                ttk.Checkbutton(frame,text="Ввод диаметра вместо радиуса",variable=diameter,
                                command=switch).grid(row=len(entries),columnspan=2,sticky="w")
                if use_diameter:
                    diameter.set(True)
                    switch()

        # LAB4: ПРИМЕНЕНИЕ СВОЙСТВ — проверяем ввод через конструктор и сохраняем прежний стиль фигуры.
        def save():
            try:
                style_id = shape.style_id if shape else self.current_style
                if spline_text is not None:
                    points = [Point(*map(float,line.replace(",",".").split()))
                              for line in spline_text.get("1.0","end").splitlines() if line.strip()]
                    result = Spline.from_points(points,style_id)
                else:
                    data = {k:float(e.get().replace(",",".")) for k,e in entries.items()}
                    if diameter is not None and diameter.get():
                        data["r"] /= 2
                    result = cls(data,style_id)
            except (TypeError, ValueError) as exc:
                messagebox.showerror(cls.label,str(exc),parent=dialog)
                return
            dialog.destroy()
            self.cancel_shape()
            self.store_shape(result,index)

        button = ttk.Button(frame,text="Применить",command=save)
        if spline_text is not None:
            button.pack(anchor="e",pady=(8,0))
        else:
            button.grid(row=len(entries)+1,column=1,pady=(8,0))
        dialog.bind("<Return>",lambda _e: save() if spline_text is None else None)

    def edit_primitive(self):
        index = self._selected_index
        if index is not None and isinstance(self._objects[index],Primitive):
            self.shape_dialog(type(self._objects[index]),index)

    # LAB4: ДОПУСК ПРИВЯЗКИ — перевод 10 пикселей в единицы чертежа.
    def snap_at(self, p):
        if not self.snaps_enabled.get():
            return None
        # LAB4: ОПОРА ПРИВЯЗКИ — предыдущая точка нужна для касательной и перпендикуляра.
        anchor = self.shape_points[-1] if self.shape_points else (self._p1 if self._awaiting == 2 else None)
        return nearest_snap(self._objects,p,10/self.canvas._scale,anchor)

    # LAB4: КОНТРОЛЬНЫЕ ТОЧКИ — предпросмотр при перетаскивании и запись при отпускании.
    def drag_handle(self, event, commit=False):
        if self.shape_tool or self._awaiting or self._selected_index is None:
            return
        index = self._selected_index
        shape = self._objects[index]
        handles = shape.handles() if isinstance(shape,Primitive) else [shape.p1,shape.p2]
        if self.canvas.handle_index is None:
            if commit:
                return
            # LAB4: ПОИСК РУЧКИ — проверяем расстояние от клика до маркера в пикселях.
            for i,p in enumerate(handles):
                x,y = self.canvas.world_to_screen(p.x,p.y)
                if math.hypot(event.x-x,event.y-y) <= 9:
                    self.canvas.handle_index = i
                    return "break"
            return
        p = self.canvas.screen_to_world(event.x,event.y)
        handle = self.canvas.handle_index
        if commit:
            self.canvas.handle_index = None
        try:
            if isinstance(shape,Primitive):
                result = shape.moved(handle,p)
            else:
                from geometry import Segment
                result = SegmentShape(Segment(p,shape.p2) if handle == 0 else Segment(shape.p1,p),shape.style_id)
        except ValueError:
            if commit:
                self.canvas.set_objects(self._objects)
            return "break"
        if commit:
            if isinstance(result,SegmentShape):
                self._objects[index] = result
                self._p1,self._p2 = result.p1,result.p2
                self.canvas.set_objects(self._objects)
                self._refresh_segment_editor()
                self._write_fields_from_points()
                self._update_info()
            else:
                self.store_shape(result,index)
        else:
            # LAB4: ПРЕДПРОСМОТР РУЧКИ — обновляем холст, запись в сцену происходит при отпускании.
            self.canvas.objects[index] = result
            self.canvas.redraw()
        return "break"

    def move_drag(self, event):
        if self.canvas.handle_index is not None:
            return self.drag_handle(event)


TOOLS_BY_CLASS = {cls:modes for _,cls,modes in TOOLS}
