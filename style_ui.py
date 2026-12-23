"""Tk controls for the shared line palette."""

import math
import tkinter as tk
from tkinter import messagebox, ttk

from line_styles import PRESETS, stroke_points


class StyleMenu(ttk.Menubutton):
    def __init__(self, parent, palette, command):
        super().__init__(parent)
        self.palette = palette
        self.command = command
        self.menu = tk.Menu(self, tearoff=False)
        self.configure(menu=self.menu)
        self.images = []
        self.refresh()

    def refresh(self):
        self.menu.delete(0, tk.END)
        self.images.clear()
        for key, style in self.palette.styles.items():
            image = self.preview(style)
            self.images.append(image)
            self.menu.add_command(label=style.name, image=image, compound="left",
                                  command=lambda key=key: self.command(key))

    def preview(self, style):
        image = tk.PhotoImage(master=self, width=92, height=16)
        units = 2.5
        if style.kind == "break":
            units = min(units, 6 / style.break_height, 30 / (style.break_width * style.break_count))
        elif style.kind == "wave":
            units = min(units, 6 / style.amplitude)
        points = stroke_points(style, 3, 8, 88, 8, units)
        pattern = style.pattern()
        radius = max(0, round(style.width * units / 2 - .25))
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            count = max(1, math.ceil(math.hypot(x2-x1, y2-y1)))
            for i in range(count + 1):
                x = round(x1 + (x2-x1)*i/count)
                y = round(y1 + (y2-y1)*i/count)
                if pattern:
                    t = (x - 3) / units % sum(pattern)
                    for part, size in enumerate(pattern):
                        if t < size:
                            break
                        t -= size
                    if part % 2:
                        continue
                image.put("#252e35", to=(x-radius, y-radius, x+radius+1, y+radius+1))
        return image


class StyleEditor(tk.Toplevel):
    def __init__(self, parent, palette, on_change):
        super().__init__(parent)
        self.title("Палитра стилей линий")
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)
        self.palette = palette
        self.on_change = on_change
        self.key = None
        self.template = "main"
        self.templates = tuple(PRESETS)
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        self.choices = StyleMenu(frame, palette, self.load)
        self.choices.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Button(frame, text="Новый стиль", command=lambda: self.load(None)).grid(row=0, column=2)
        self.preview = ttk.Label(frame)
        self.preview.grid(row=1, columnspan=3, pady=6)
        self.entries = []
        for row, label in enumerate(("Название", "Толщина, мм", "Штрих, мм", "Интервал, мм"), start=2):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            entry = ttk.Entry(frame)
            entry.grid(row=row, column=1, columnspan=2, sticky="ew")
            self.entries.append(entry)
        self.wave_fields = []
        self.syncing_wave = False
        for row, label in enumerate(("Шаг волны, мм", "Частота, волн/мм"), start=6):
            caption = ttk.Label(frame, text=label)
            value = tk.StringVar(self)
            entry = ttk.Entry(frame, textvariable=value)
            caption.grid(row=row, column=0, sticky="w", pady=3)
            entry.grid(row=row, column=1, columnspan=2, sticky="ew")
            self.wave_fields.append((caption, entry, value))
            value.trace_add("write", lambda *_args, index=row-6: self.sync_wave(index))
        # LAB4: РЕДАКТОР СТИЛЕЙ — поля излома и амплитуды волны.
        self.break_fields = []
        for row, label in enumerate(("Ширина излома, мм", "Высота выступа, мм", "Количество изломов"), start=6):
            caption = ttk.Label(frame, text=label)
            entry = ttk.Entry(frame)
            caption.grid(row=row, column=0, sticky="w", pady=3)
            entry.grid(row=row, column=1, columnspan=2, sticky="ew")
            self.break_fields.append((caption, entry))
        self.amplitude_label = ttk.Label(frame, text="Амплитуда, мм")
        self.amplitude_entry = ttk.Entry(frame)
        self.amplitude_label.grid(row=8, column=0, sticky="w", pady=3)
        self.amplitude_entry.grid(row=8, column=1, columnspan=2, sticky="ew")
        ttk.Label(frame, text="Начертание").grid(row=9, column=0, sticky="w")
        self.kind = ttk.Combobox(frame, values=[s.name for s in PRESETS.values()], width=39)
        self.kind.grid(row=9, column=1, columnspan=2, sticky="ew")
        self.kind.bind("<<ComboboxSelected>>", self.change_template)
        ttk.Button(frame, text="Сохранить", command=self.save).grid(row=10, column=2, pady=(10, 0))
        self.load("main")

    def load(self, key):
        self.key = key
        style = self.palette.styles[key] if key else PRESETS[self.template]
        if key:
            self.template = key if key in PRESETS else style.template
        self.choices.configure(text=style.name if key else "Новый стиль")
        self.kind.configure(state="readonly")
        self.kind.current(self.templates.index(self.template))
        if key:
            self.kind.configure(state="disabled")
        self.fill(style, style.name if key else "")

    def fill(self, style, name):
        for entry, value in zip(self.entries, (name, style.width, style.dash, style.gap)):
            entry.configure(state="normal")
            entry.delete(0, tk.END)
            entry.insert(0, value if isinstance(value, str) else f"{value:.10g}")
        if self.key in PRESETS:
            self.entries[0].configure(state="readonly")
        if not style.pattern():
            for entry in self.entries[2:]:
                entry.configure(state="disabled")
        self.syncing_wave = True
        for (caption, entry, value), number in zip(self.wave_fields, (style.wavelength, 1/style.wavelength)):
            value.set(f"{number:.12g}")
            for widget in (caption, entry):
                if style.kind == "wave":
                    widget.grid()
                else:
                    widget.grid_remove()
        self.syncing_wave = False
        self.amplitude_entry.delete(0, tk.END)
        self.amplitude_entry.insert(0, f"{style.amplitude:g}")
        for widget in (self.amplitude_label, self.amplitude_entry):
            if style.kind == "wave":
                widget.grid()
            else:
                widget.grid_remove()
        for (caption, entry), number in zip(
                self.break_fields, (style.break_width, style.break_height, style.break_count)):
            entry.delete(0, tk.END)
            entry.insert(0, f"{number:.12g}")
            for widget in (caption, entry):
                if style.kind == "break":
                    widget.grid()
                else:
                    widget.grid_remove()
        self.image = self.choices.preview(style)
        self.preview.configure(image=self.image)

    def change_template(self, _event):
        self.template = self.templates[self.kind.current()]
        self.fill(PRESETS[self.template], self.entries[0].get())

    def sync_wave(self, index):
        if self.syncing_wave:
            return
        try:
            number = float(self.wave_fields[index][2].get().replace(",", "."))
            reciprocal = 1 / number if math.isfinite(number) and number > 0 else None
        except ValueError:
            reciprocal = None
        self.syncing_wave = True
        self.wave_fields[1-index][2].set(f"{reciprocal:.12g}" if reciprocal is not None else "")
        self.syncing_wave = False

    def save(self):
        try:
            values = [float(e.get().replace(",", ".")) for e in self.entries[1:]]
            wavelength = 4
            amplitude = .7
            if PRESETS[self.template].kind == "wave":
                raw = self.wave_fields[0][2].get().replace(",", ".")
                try:
                    wavelength = float(raw)
                except ValueError:
                    raise ValueError("Введите шаг волны или частоту.") from None
                try:
                    amplitude = float(self.amplitude_entry.get().replace(",", "."))
                except ValueError:
                    raise ValueError("Введите амплитуду волны.") from None
            break_options = {}
            if PRESETS[self.template].kind == "break":
                try:
                    width, height = (float(entry.get().replace(",", "."))
                                     for _, entry in self.break_fields[:2])
                    count = int(self.break_fields[2][1].get())
                except ValueError:
                    raise ValueError("Введите размеры излома и целое количество.") from None
                break_options = {"break_width": width, "break_height": height, "break_count": count}
            key = self.palette.save(self.key, self.entries[0].get(), self.template,
                                    *values, wavelength=wavelength, amplitude=amplitude, **break_options)
        except ValueError as error:
            messagebox.showerror("Стиль линии", str(error), parent=self)
            return
        self.choices.refresh()
        self.load(key)
        self.on_change()
