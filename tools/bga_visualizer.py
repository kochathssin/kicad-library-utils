#!/usr/bin/env python3
"""
KiCad BGA Footprint Visualizer & YAML Generator

Interactive tool for creating KiCad BGA footprint definitions with visual pad selection.
Generates YAML output compatible with KiCad footprint definitions.

Usage:
  ./bga_visualizer.py                                    # Start with default values
  ./bga_visualizer.py <yaml_file> <package_name>        # Load specific package from YAML
"""

import argparse
import re
import sys
import tkinter as tk
from collections import OrderedDict
from tkinter import filedialog, messagebox, ttk

import matplotlib.pyplot as plt
import numpy as np
import yaml
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Circle


class BGAVisualizer:
    def __init__(
        self,
        layout_x=10,
        layout_y=10,
        pitch=1.0,
        body_size_x=10.0,
        body_size_y=10.0,
        pad_diameter=0.4,
        mask_margin=0.05,
        footprint_name="BGA_Package_10x10mm_Layout10x10_P1.0mm",
        manufacturer="",
        device_type="BGA",
        description="",
        compatible_mpns="",
        size_source="",
    ):
        self.root = tk.Tk()
        self.root.title("KiCad BGA Footprint Visualizer")
        self.root.geometry("1200x800")

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.layout_x = tk.IntVar(value=layout_x)
        self.layout_y = tk.IntVar(value=layout_y)
        self.pitch = tk.DoubleVar(value=pitch)
        self.body_size_x = tk.DoubleVar(value=body_size_x)
        self.body_size_y = tk.DoubleVar(value=body_size_y)
        self.pad_diameter = tk.DoubleVar(value=pad_diameter)
        self.mask_margin = tk.DoubleVar(value=mask_margin)

        self.footprint_name = tk.StringVar(value=footprint_name)
        self.manufacturer = tk.StringVar(value=manufacturer)
        self.device_type = tk.StringVar(value=device_type)
        self.description = tk.StringVar(value=description)
        self.compatible_mpns = tk.StringVar(value=compatible_mpns)
        self.size_source = tk.StringVar(value=size_source)

        self.grid_state = {}

        self.rect_start = None
        self.rect_selector = None
        self.selection_rect = None

        self._shutting_down = False

        self.setup_ui()
        self.update_grid()

    def setup_ui(self):
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        left_panel = ttk.Frame(main_frame)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        right_panel = ttk.Frame(main_frame)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.setup_controls(left_panel)
        self.setup_visualization(right_panel)

    def setup_controls(self, parent):
        info_frame = ttk.LabelFrame(parent, text="Footprint Information", padding=10)
        info_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(info_frame, text="Name:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(info_frame, textvariable=self.footprint_name, width=30).grid(
            row=0, column=1, pady=2
        )

        ttk.Label(info_frame, text="Manufacturer:").grid(
            row=1, column=0, sticky=tk.W, pady=2
        )
        ttk.Entry(info_frame, textvariable=self.manufacturer, width=30).grid(
            row=1, column=1, pady=2
        )

        ttk.Label(info_frame, text="Device Type:").grid(
            row=2, column=0, sticky=tk.W, pady=2
        )
        ttk.Entry(info_frame, textvariable=self.device_type, width=30).grid(
            row=2, column=1, pady=2
        )

        ttk.Label(info_frame, text="Description:").grid(
            row=3, column=0, sticky=tk.W, pady=2
        )
        ttk.Entry(info_frame, textvariable=self.description, width=30).grid(
            row=3, column=1, pady=2
        )

        ttk.Label(info_frame, text="Compatible MPNs:").grid(
            row=4, column=0, sticky=tk.W, pady=2
        )
        ttk.Entry(info_frame, textvariable=self.compatible_mpns, width=30).grid(
            row=4, column=1, pady=2
        )

        ttk.Label(info_frame, text="Size Source:").grid(
            row=5, column=0, sticky=tk.W, pady=2
        )
        ttk.Entry(info_frame, textvariable=self.size_source, width=30).grid(
            row=5, column=1, pady=2
        )

        params_frame = ttk.LabelFrame(parent, text="BGA Parameters", padding=10)
        params_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(params_frame, text="Layout X:").grid(
            row=0, column=0, sticky=tk.W, pady=2
        )
        layout_x_spinbox = ttk.Spinbox(
            params_frame,
            from_=1,
            to=50,
            textvariable=self.layout_x,
            width=15,
            command=self.on_layout_change,
        )
        layout_x_spinbox.grid(row=0, column=1, pady=2)
        layout_x_spinbox.bind(
            "<KeyRelease>", lambda e: self.root.after(100, self.on_layout_change)
        )

        ttk.Label(params_frame, text="Layout Y:").grid(
            row=1, column=0, sticky=tk.W, pady=2
        )
        layout_y_spinbox = ttk.Spinbox(
            params_frame,
            from_=1,
            to=50,
            textvariable=self.layout_y,
            width=15,
            command=self.on_layout_change,
        )
        layout_y_spinbox.grid(row=1, column=1, pady=2)
        layout_y_spinbox.bind(
            "<KeyRelease>", lambda e: self.root.after(100, self.on_layout_change)
        )

        ttk.Label(params_frame, text="Pitch (mm):").grid(
            row=2, column=0, sticky=tk.W, pady=2
        )
        pitch_entry = ttk.Entry(params_frame, textvariable=self.pitch, width=15)
        pitch_entry.grid(row=2, column=1, pady=2)
        pitch_entry.bind(
            "<KeyRelease>", lambda e: self.root.after(100, self.update_grid)
        )

        ttk.Label(params_frame, text="Body Size X (mm):").grid(
            row=3, column=0, sticky=tk.W, pady=2
        )
        body_x_entry = ttk.Entry(params_frame, textvariable=self.body_size_x, width=15)
        body_x_entry.grid(row=3, column=1, pady=2)
        body_x_entry.bind(
            "<KeyRelease>", lambda e: self.root.after(100, self.update_grid)
        )

        ttk.Label(params_frame, text="Body Size Y (mm):").grid(
            row=4, column=0, sticky=tk.W, pady=2
        )
        body_y_entry = ttk.Entry(params_frame, textvariable=self.body_size_y, width=15)
        body_y_entry.grid(row=4, column=1, pady=2)
        body_y_entry.bind(
            "<KeyRelease>", lambda e: self.root.after(100, self.update_grid)
        )

        ttk.Label(params_frame, text="Pad Diameter (mm):").grid(
            row=5, column=0, sticky=tk.W, pady=2
        )
        pad_diameter_entry = ttk.Entry(
            params_frame, textvariable=self.pad_diameter, width=15
        )
        pad_diameter_entry.grid(row=5, column=1, pady=2)
        pad_diameter_entry.bind(
            "<KeyRelease>", lambda e: self.root.after(100, self.update_grid)
        )

        ttk.Label(params_frame, text="Mask Margin (mm):").grid(
            row=6, column=0, sticky=tk.W, pady=2
        )
        mask_margin_entry = ttk.Entry(
            params_frame, textvariable=self.mask_margin, width=15
        )
        mask_margin_entry.grid(row=6, column=1, pady=2)
        mask_margin_entry.bind(
            "<KeyRelease>", lambda e: self.root.after(100, self.update_grid)
        )

        control_frame = ttk.LabelFrame(parent, text="Controls", padding=10)
        control_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(control_frame, text="Update Grid", command=self.update_grid).pack(
            fill=tk.X, pady=2
        )
        ttk.Button(control_frame, text="Disable All", command=self.clear_all).pack(
            fill=tk.X, pady=2
        )
        ttk.Button(control_frame, text="Enable All", command=self.select_all).pack(
            fill=tk.X, pady=2
        )
        ttk.Button(
            control_frame, text="Invert All", command=self.invert_selection
        ).pack(fill=tk.X, pady=2)

        export_frame = ttk.LabelFrame(parent, text="Export", padding=10)
        export_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(export_frame, text="Generate YAML", command=self.generate_yaml).pack(
            fill=tk.X, pady=2
        )
        ttk.Button(export_frame, text="Save YAML", command=self.save_yaml).pack(
            fill=tk.X, pady=2
        )
        ttk.Button(
            export_frame, text="Load Configuration", command=self.load_config
        ).pack(fill=tk.X, pady=2)
        ttk.Button(
            export_frame, text="Save Configuration", command=self.save_config
        ).pack(fill=tk.X, pady=2)

        info_label_frame = ttk.LabelFrame(parent, text="Selection Info", padding=10)
        info_label_frame.pack(fill=tk.X, pady=(0, 10))

        self.selection_info = tk.StringVar(value="No pads selected")
        ttk.Label(info_label_frame, textvariable=self.selection_info).pack()

    def setup_visualization(self, parent):
        self.fig, self.ax = plt.subplots(figsize=(8, 8))
        self.canvas = FigureCanvasTkAgg(self.fig, parent)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.canvas.mpl_connect("button_press_event", self.on_click)
        self.canvas.mpl_connect("button_release_event", self.on_release)
        self.canvas.mpl_connect("motion_notify_event", self.on_motion)

        toolbar_frame = ttk.Frame(parent)
        toolbar_frame.pack(fill=tk.X)

        ttk.Label(
            toolbar_frame,
            text="Left click: Toggle pad | Left drag: Rectangle select | Right click: Toggle pad existence",
        ).pack(side=tk.LEFT)

    def get_pad_name(self, row, col):
        # TODO: Allow to specify in the interface the letters, use these as default
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if row < len(letters):
            row_letter = letters[row]
        else:
            # For more than 26 rows, use AA, AB, AC, etc.
            row_letter = letters[row // 26 - 1] + letters[row % 26]
        return f"{row_letter}{col + 1}"

    def get_pad_position(self, row, col):
        layout_x = self.layout_x.get()
        layout_y = self.layout_y.get()
        pitch = self.pitch.get()

        x = (col - (layout_x - 1) / 2) * pitch
        y = ((layout_y - 1) / 2 - row) * pitch

        return x, y

    def update_grid(self):
        self.ax.clear()

        layout_x = self.layout_x.get()
        layout_y = self.layout_y.get()
        pitch = self.pitch.get()
        pad_radius = self.pad_diameter.get() / 2

        if not self.grid_state:
            for row in range(layout_y):
                for col in range(layout_x):
                    pad_name = self.get_pad_name(row, col)
                    self.grid_state[pad_name] = True

        body_x = self.body_size_x.get()
        body_y = self.body_size_y.get()

        grid_extent_x = (layout_x - 1) * pitch
        grid_extent_y = (layout_y - 1) * pitch

        actual_body_x = max(body_x, grid_extent_x + pitch)
        actual_body_y = max(body_y, grid_extent_y + pitch)

        body_rect = plt.Rectangle(
            (-actual_body_x / 2, -actual_body_y / 2),
            actual_body_x,
            actual_body_y,
            fill=False,
            edgecolor="black",
            linewidth=2,
        )
        self.ax.add_patch(body_rect)

        label_fontsize = max(
            6, min(12, pitch * 8)
        )  # Scale font with pitch, between 6-12pt

        # TODO: Allow to specify in the interface the letters, use these as default
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for row in range(layout_y):
            y_pos = ((layout_y - 1) / 2 - row) * pitch
            if row < len(letters):
                row_letter = letters[row]
            else:
                # For more than 26 rows, use AA, AB, AC, etc.
                row_letter = letters[row // 26 - 1] + letters[row % 26]

            grid_extent_x = (layout_x - 1) * pitch / 2
            label_offset = max(pitch * 0.7, 1.0)

            self.ax.text(
                -grid_extent_x - label_offset,
                y_pos,
                row_letter,
                fontsize=label_fontsize,
                ha="center",
                va="center",
                fontweight="bold",
                color="darkblue",
            )
            self.ax.text(
                grid_extent_x + label_offset,
                y_pos,
                row_letter,
                fontsize=label_fontsize,
                ha="center",
                va="center",
                fontweight="bold",
                color="darkblue",
            )

        for col in range(layout_x):
            x_pos = (col - (layout_x - 1) / 2) * pitch
            col_num = str(col + 1)

            grid_extent_y = (layout_y - 1) * pitch / 2
            label_offset = max(pitch * 0.7, 1.0)  # Scale offset with pitch

            self.ax.text(
                x_pos,
                grid_extent_y + label_offset,
                col_num,
                fontsize=label_fontsize,
                ha="center",
                va="center",
                fontweight="bold",
                color="darkblue",
            )
            self.ax.text(
                x_pos,
                -grid_extent_y - label_offset,
                col_num,
                fontsize=label_fontsize,
                ha="center",
                va="center",
                fontweight="bold",
                color="darkblue",
            )

        pin1_x = -(layout_x - 1) * pitch / 2
        pin1_y = (layout_y - 1) * pitch / 2
        self.ax.plot(pin1_x - pitch / 4, pin1_y + pitch / 4, "r^", markersize=8)
        self.ax.text(
            pin1_x - pitch / 2,
            pin1_y + pitch / 2,
            "PIN 1",
            fontsize=8,
            ha="center",
            va="center",
            color="red",
            fontweight="bold",
        )

        self.pad_circles = {}
        for row in range(layout_y):
            for col in range(layout_x):
                pad_name = self.get_pad_name(row, col)
                x, y = self.get_pad_position(row, col)

                if pad_name not in self.grid_state:
                    self.grid_state[pad_name] = True

                if self.grid_state[pad_name]:
                    color = "lightgreen"
                    alpha = 0.8
                    edgecolor = "darkgreen"
                    linewidth = 1
                else:
                    color = "lightgray"
                    alpha = 0.3
                    edgecolor = "gray"
                    linewidth = 1

                circle = Circle(
                    (x, y),
                    pad_radius,
                    facecolor=color,
                    alpha=alpha,
                    edgecolor=edgecolor,
                    linewidth=linewidth,
                    picker=True,
                    gid=pad_name,
                )
                self.ax.add_patch(circle)
                self.pad_circles[pad_name] = circle

                if layout_x <= 15 and layout_y <= 15:
                    text_color = "black" if self.grid_state[pad_name] else "darkgray"
                    self.ax.text(
                        x,
                        y,
                        pad_name,
                        fontsize=6,
                        ha="center",
                        va="center",
                        color=text_color,
                        fontweight="normal",
                    )

        body_x = self.body_size_x.get()
        body_y = self.body_size_y.get()

        label_margin_x = max(pitch * 1.5, 2.0)
        label_margin_y = max(pitch * 1.5, 2.0)

        self.ax.set_xlim(-body_x / 2 - label_margin_x, body_x / 2 + label_margin_x)
        self.ax.set_ylim(-body_y / 2 - label_margin_y, body_y / 2 + label_margin_y)

        self.ax.set_aspect("equal")
        self.ax.grid(True, alpha=0.3)
        self.ax.set_xlabel("X (mm)")
        self.ax.set_ylabel("Y (mm)")
        self.ax.set_title(
            f"BGA Layout: {layout_x}×{layout_y}, Pitch: {pitch}mm, Body: {body_x:.1f}×{body_y:.1f}mm"
        )

        self.canvas.draw()
        self.update_selection_info()

    def on_click(self, event):
        if event.inaxes != self.ax:
            return

        if event.button == 1:
            min_dist = float("inf")
            closest_pad = None

            for pad_name, circle in self.pad_circles.items():
                center = circle.center
                dist = np.sqrt(
                    (event.xdata - center[0]) ** 2 + (event.ydata - center[1]) ** 2
                )
                if dist < min_dist and dist < self.pad_diameter.get():
                    min_dist = dist
                    closest_pad = pad_name

            if closest_pad:
                self.grid_state[closest_pad] = not self.grid_state[closest_pad]
                self.update_grid()
            else:
                self.rect_start = (event.xdata, event.ydata)

        elif event.button == 3:  # Right click
            min_dist = float("inf")
            closest_pad = None

            for pad_name, circle in self.pad_circles.items():
                center = circle.center
                dist = np.sqrt(
                    (event.xdata - center[0]) ** 2 + (event.ydata - center[1]) ** 2
                )
                if dist < min_dist and dist < self.pad_diameter.get():
                    min_dist = dist
                    closest_pad = pad_name

            if closest_pad:
                self.grid_state[closest_pad] = not self.grid_state[closest_pad]
                self.update_grid()

    def on_layout_change(self):
        try:
            self.grid_state = {}
            self.update_grid()
        except (tk.TclError, ValueError):
            pass

    def on_release(self, event):
        if event.inaxes != self.ax or self.rect_start is None:
            return

        if event.button == 1:  # Left mouse button release
            x_start, y_start = self.rect_start
            x_end, y_end = event.xdata, event.ydata

            if x_start != x_end and y_start != y_end:
                x_min, x_max = min(x_start, x_end), max(x_start, x_end)
                y_min, y_max = min(y_start, y_end), max(y_start, y_end)

                pads_in_rect = []
                for pad_name, circle in self.pad_circles.items():
                    if self.grid_state.get(pad_name, False):
                        center_x, center_y = circle.center
                        if x_min <= center_x <= x_max and y_min <= center_y <= y_max:
                            pads_in_rect.append(pad_name)

                for pad_name in pads_in_rect:
                    self.grid_state[pad_name] = not self.grid_state[pad_name]

            if self.selection_rect:
                self.selection_rect.remove()
                self.selection_rect = None

            self.rect_start = None
            self.update_grid()

    def on_motion(self, event):
        if getattr(self, "_shutting_down", False):
            return

        if self.rect_start is not None and event.inaxes == self.ax:
            if self.selection_rect:
                self.selection_rect.remove()

            x_start, y_start = self.rect_start
            width = event.xdata - x_start
            height = event.ydata - y_start

            self.selection_rect = plt.Rectangle(
                (x_start, y_start),
                width,
                height,
                fill=False,
                edgecolor="blue",
                linewidth=2,
                linestyle="--",
            )
            self.ax.add_patch(self.selection_rect)
            self.canvas.draw_idle()

    def clear_all(self):
        for pad_name in self.grid_state:
            self.grid_state[pad_name] = False
        self.update_grid()

    def select_all(self):
        for pad_name in self.grid_state:
            self.grid_state[pad_name] = True
        self.update_grid()

    def invert_selection(self):
        for pad_name in self.grid_state:
            self.grid_state[pad_name] = not self.grid_state[pad_name]
        self.update_grid()

    def update_selection_info(self):
        total_existing = sum(1 for exists in self.grid_state.values() if exists)
        skipped_pads = [pad for pad, exists in self.grid_state.items() if not exists]
        total_pads = len(self.grid_state)

        info = f"Enabled: {total_existing}/{total_pads} pads"
        if skipped_pads:
            info += f", Skipped: {len(skipped_pads)} pads"

        self.selection_info.set(info)

    def get_skipped_pads(self):
        skipped = []
        for pad_name, exists in self.grid_state.items():
            if not exists:
                skipped.append(pad_name)

        def pad_sort_key(pad_name):
            match = re.match(r"([A-Z]+)(\d+)", pad_name)
            if match:
                letters, number = match.groups()
                # Convert letters to number (A=0, B=1, AA=26, etc.)
                row_num = 0
                for i, letter in enumerate(letters):
                    row_num += (ord(letter) - ord("A") + 1) * (
                        26 ** (len(letters) - i - 1)
                    )
                row_num -= 1
                return (row_num, int(number))
            return (0, 0)

        return sorted(skipped, key=pad_sort_key)

    def convert_to_row_skips(self, skipped_pads):
        if not skipped_pads:
            return None

        layout_x = self.layout_x.get()
        layout_y = self.layout_y.get()

        row_skips = []

        for row in range(layout_y):
            row_letter = self.get_row_letter(row)
            skipped_cols = []

            for col in range(layout_x):
                pad_name = f"{row_letter}{col + 1}"
                if pad_name in skipped_pads:
                    skipped_cols.append(col + 1)

            row_skips.append(skipped_cols)

        while row_skips and not row_skips[-1]:
            row_skips.pop()

        return row_skips if any(row_skips) else None

    def generate_yaml(self):
        """Generate YAML output"""
        skipped_pads = self.get_skipped_pads()

        yaml_lines = []
        yaml_lines.append(f"{self.footprint_name.get()}:")
        yaml_lines.append(f"  manufacturer: '{self.manufacturer.get()}'")
        yaml_lines.append(f"  device_type: {self.device_type.get()}")
        yaml_lines.append(f"  description: '{self.description.get()}'")
        yaml_lines.append(f"  size_source: '{self.size_source.get()}'")
        yaml_lines.append(f"  body_size_x: {float(self.body_size_x.get())}")
        yaml_lines.append(f"  body_size_y: {float(self.body_size_y.get())}")
        yaml_lines.append(f"  pitch: {float(self.pitch.get())}")
        yaml_lines.append(f"  pad_diameter: {float(self.pad_diameter.get())}")
        yaml_lines.append(f"  mask_margin: {float(self.mask_margin.get())}")
        yaml_lines.append(f"  layout_x: {int(self.layout_x.get())}")
        yaml_lines.append(f"  layout_y: {int(self.layout_y.get())}")

        mpns = [
            mpn.strip() for mpn in self.compatible_mpns.get().split(",") if mpn.strip()
        ]
        if mpns:
            yaml_lines.append("  compatible_mpns:")
            for mpn in mpns:
                yaml_lines.append(f"  - {mpn}")

        if skipped_pads:
            row_groups = {}
            for pad in skipped_pads:
                match = re.match(r"([A-Z]+)(\d+)", pad)
                if match:
                    row_letter = match.group(1)
                    if row_letter not in row_groups:
                        row_groups[row_letter] = []
                    row_groups[row_letter].append(pad)

            layout_y = self.layout_y.get()
            pad_lines = []

            for row in range(layout_y):
                row_letter = self.get_row_letter(row)
                if row_letter in row_groups:
                    row_pads = ",".join(row_groups[row_letter])
                    pad_lines.append(f"    {row_pads},")

            if pad_lines:
                pad_lines[-1] = pad_lines[-1].rstrip(",")

            if pad_lines:
                yaml_lines.append("  pad_skips: [")
                yaml_lines.extend(pad_lines)
                yaml_lines.append("  ]")

        yaml_output = "\n".join(yaml_lines)

        self.show_yaml_output(yaml_output)

    def get_row_letter(self, row):
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if row < len(letters):
            return letters[row]
        else:
            # For more than 26 rows, use AA, AB, AC, etc.
            return letters[row // 26 - 1] + letters[row % 26]

    def show_yaml_output(self, yaml_content):
        popup = tk.Toplevel(self.root)
        popup.title("Generated Package definition")
        popup.geometry("800x600")

        text_frame = ttk.Frame(popup)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        text_widget = tk.Text(text_frame, wrap=tk.NONE, font=("Courier", 10))
        scrollbar_y = ttk.Scrollbar(
            text_frame, orient=tk.VERTICAL, command=text_widget.yview
        )
        scrollbar_x = ttk.Scrollbar(
            text_frame, orient=tk.HORIZONTAL, command=text_widget.xview
        )
        text_widget.configure(
            yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set
        )

        text_widget.grid(row=0, column=0, sticky="nsew")
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        scrollbar_x.grid(row=1, column=0, sticky="ew")

        text_frame.grid_rowconfigure(0, weight=1)
        text_frame.grid_columnconfigure(0, weight=1)

        text_widget.insert(tk.END, yaml_content)
        text_widget.config(state=tk.DISABLED)

        button_frame = ttk.Frame(popup)
        button_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        def copy_to_clipboard():
            popup.clipboard_clear()
            popup.clipboard_append(yaml_content)

        ttk.Button(
            button_frame, text="Copy to Clipboard", command=copy_to_clipboard
        ).pack(side=tk.RIGHT)
        ttk.Button(button_frame, text="Close", command=popup.destroy).pack(
            side=tk.RIGHT, padx=(0, 10)
        )

    def save_yaml(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".yaml",
            filetypes=[("YAML files", "*.yaml"), ("All files", "*.*")],
            title="Save YAML file",
        )

        if filename:
            try:
                skipped_pads = self.get_skipped_pads()

                footprint_data = OrderedDict(
                    [
                        ("manufacturer", self.manufacturer.get()),
                        ("device_type", self.device_type.get()),
                        ("description", self.description.get()),
                        (
                            "compatible_mpns",
                            [
                                mpn.strip()
                                for mpn in self.compatible_mpns.get().split(",")
                                if mpn.strip()
                            ],
                        ),
                        ("size_source", self.size_source.get()),
                        ("body_size_x", float(self.body_size_x.get())),
                        ("body_size_y", float(self.body_size_y.get())),
                        ("pitch", float(self.pitch.get())),
                        ("pad_diameter", float(self.pad_diameter.get())),
                        ("mask_margin", float(self.mask_margin.get())),
                        ("layout_x", int(self.layout_x.get())),
                        ("layout_y", int(self.layout_y.get())),
                    ]
                )

                if skipped_pads:
                    footprint_data["pad_skips"] = skipped_pads

                yaml_dict = {self.footprint_name.get(): footprint_data}

                with open(filename, "w") as f:
                    yaml.dump(yaml_dict, f, default_flow_style=False, sort_keys=False)

                messagebox.showinfo("Success", f"YAML saved to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save file: {str(e)}")

    def load_config(self):
        filename = filedialog.askopenfilename(
            filetypes=[
                ("YAML files", "*.yaml"),
                ("JSON files", "*.json"),
                ("All files", "*.*"),
            ],
            title="Load configuration file",
        )

        if filename:
            try:
                with open(filename, "r") as f:
                    if filename.endswith(".yaml") or filename.endswith(".yml"):
                        data = yaml.safe_load(f)
                    else:
                        import json

                        data = json.load(f)

                if isinstance(data, dict):
                    first_key = next(iter(data))
                    config = data[first_key]

                    self.footprint_name.set(first_key)
                    self.manufacturer.set(config.get("manufacturer", ""))
                    self.device_type.set(config.get("device_type", ""))
                    self.description.set(config.get("description", ""))

                    mpns = config.get("compatible_mpns", [])
                    self.compatible_mpns.set(
                        ", ".join(mpns) if isinstance(mpns, list) else str(mpns)
                    )

                    self.size_source.set(config.get("size_source", ""))
                    self.body_size_x.set(config.get("body_size_x", 18.0))
                    self.body_size_y.set(config.get("body_size_y", 18.0))
                    self.pitch.set(config.get("pitch", 0.8))
                    self.pad_diameter.set(config.get("pad_diameter", 0.32))
                    self.mask_margin.set(config.get("mask_margin", 0.05))
                    self.layout_x.set(config.get("layout_x", 22))
                    self.layout_y.set(config.get("layout_y", 22))

                    self.grid_state = {}

                    skipped_pads = set(config.get("pad_skips", []))

                    for row in range(self.layout_y.get()):
                        for col in range(self.layout_x.get()):
                            pad_name = self.get_pad_name(row, col)
                            self.grid_state[pad_name] = pad_name not in skipped_pads

                    self.update_grid()
                    messagebox.showinfo("Success", "Configuration loaded successfully!")

            except Exception as e:
                messagebox.showerror("Error", f"Failed to load file: {str(e)}")

    def save_config(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".yaml",
            filetypes=[
                ("YAML files", "*.yaml"),
                ("JSON files", "*.json"),
                ("All files", "*.*"),
            ],
            title="Save configuration file",
        )

        if filename:
            self.save_yaml()

    def load_from_yaml(self, yaml_file, package_name):
        try:
            with open(yaml_file, "r") as f:
                data = yaml.safe_load(f)

            if package_name not in data:
                raise KeyError(f"Package '{package_name}' not found in {yaml_file}")

            config = data[package_name]

            self.footprint_name.set(package_name)
            self.manufacturer.set(config.get("manufacturer", ""))
            self.device_type.set(config.get("device_type", ""))
            self.description.set(config.get("description", ""))

            mpns = config.get("compatible_mpns", [])
            if isinstance(mpns, list):
                self.compatible_mpns.set(", ".join(mpns))
            else:
                self.compatible_mpns.set(str(mpns))

            self.size_source.set(config.get("size_source", ""))

            self.body_size_x.set(config.get("body_size_x", 10.0))
            self.body_size_y.set(config.get("body_size_y", 10.0))
            self.pitch.set(config.get("pitch", 0.8))
            self.pad_diameter.set(config.get("pad_diameter", 0.32))
            self.mask_margin.set(config.get("mask_margin", 0.05))
            self.layout_x.set(config.get("layout_x", 10))
            self.layout_y.set(config.get("layout_y", 10))

            self.grid_state = {}

            for row in range(self.layout_y.get()):
                for col in range(self.layout_x.get()):
                    pad_name = self.get_pad_name(row, col)
                    self.grid_state[pad_name] = True

            if "row_skips" in config:
                row_skips = config["row_skips"]
                for row_idx, skipped_cols in enumerate(row_skips):
                    if row_idx < self.layout_y.get():
                        row_letter = self.get_row_letter(row_idx)
                        for col in skipped_cols:
                            pad_name = f"{row_letter}{col}"
                            if pad_name in self.grid_state:
                                self.grid_state[pad_name] = False

            if "pad_skips" in config:
                pad_skips = config["pad_skips"]
                for pad_name in pad_skips:
                    pad_name_upper = pad_name.upper()
                    if pad_name_upper in self.grid_state:
                        self.grid_state[pad_name_upper] = False

            self.update_grid()

            print(f"Successfully loaded package '{package_name}' from {yaml_file}")

        except Exception as e:
            print(f"Error loading package '{package_name}' from {yaml_file}: {str(e)}")
            raise

    def on_closing(self):
        try:
            self._shutting_down = True

            if hasattr(self, "fig"):
                plt.close(self.fig)

            self.root.quit()
            self.root.destroy()

        except Exception as e:
            print(f"Error during cleanup: {e}")
        finally:
            import sys

            sys.exit(0)

    def run(self):
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.on_closing()
        except Exception as e:
            print(f"Application error: {e}")
            self.on_closing()


def main():
    parser = argparse.ArgumentParser(
        description="KiCad BGA Footprint Visualizer & YAML Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                           # Start with default values
  %(prog)s size_definitions/bga.yaml NXP_SOT2162-1_VFBGA-59_4x4mm_Layout9x9_P0.4mm
                                                     # Load specific package from YAML
        """,
    )

    parser.add_argument(
        "yaml_file", nargs="?", help="YAML file containing BGA package definitions"
    )
    parser.add_argument(
        "package_name", nargs="?", help="Name of the package to load from the YAML file"
    )

    args = parser.parse_args()

    app = BGAVisualizer()

    if args.yaml_file and args.package_name:
        try:
            app.load_from_yaml(args.yaml_file, args.package_name)
        except Exception as e:
            print(f"Failed to load package: {e}")
            sys.exit(1)
    elif args.yaml_file and not args.package_name:
        print("Error: Package name is required when YAML file is specified")
        parser.print_help()
        sys.exit(1)
    elif not args.yaml_file and args.package_name:
        print("Error: YAML file is required when package name is specified")
        parser.print_help()
        sys.exit(1)

    app.run()


if __name__ == "__main__":
    main()
