import sys
import math
import numpy as np

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider, QLineEdit, QCheckBox, QGroupBox,
    QFrame, QPushButton,
)
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer
from PyQt6.QtGui import QDoubleValidator, QFont

import pyqtgraph as pg

# pyqtgraph global look 
pg.setConfigOptions(antialias=True, useOpenGL=True)


def _style_axes(pw):
    """Apply light-theme axis styling to a PlotWidget."""
    for axis in ("left", "bottom", "right", "top"):
        ax = pw.getAxis(axis)
        ax.setPen(pg.mkPen(color="#555555"))
        ax.setTextPen(pg.mkPen(color="#333333"))
    pw.showGrid(x=True, y=True, alpha=0.35)


COLORS = [
    "#c0392b", "#27ae60", "#d68910", "#7d3c98",
    "#148f77", "#1a5276", "#ca6f1e", "#880e4f",
]

DEFUZZ_COLORS = [
    "#c0392b", "#1e8449", "#b7770d", "#6c3483",
    "#117a65", "#a04000",
]

ANIM_TICK_MS = 16   # ~60 fps animation tick


#  INPUT PANEL

class MembershipPanel(QWidget):
    """One input variable: plot + slider + text box."""

    SLIDER_STEPS = 2000

    def __init__(self, system_input: dict, parent=None):
        super().__init__(parent)

        self.fuzzify  = system_input["fuzzify"]
        self.x_min, self.x_max = system_input["range"]
        self.step     = system_input.get("step", None)
        self.name     = system_input["name"]

        # Animation parameters (None means this input is not animated)
        anim = system_input.get("animate", None)
        if anim is not None:
            self.anim_speed  = float(anim.get("speed",  1.0))
            self.anim_offset = float(anim.get("offset", 0.0))
            self.anim_min    = float(anim.get("min",    self.x_min))
            self.anim_max    = float(anim.get("max",    self.x_max))
        else:
            self.anim_speed = None   # sentinel: no animation

        self._building = False

        self.xs     = np.linspace(self.x_min, self.x_max, 400)
        self.labels = list(self.fuzzify(self.xs[0]).keys())

        # layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # title — small ~ marker if this input will be animated
        anim_marker = "  ~" if anim is not None else ""
        title = QLabel(f"{self.name}  [{self.x_min}, {self.x_max}]{anim_marker}")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Sans", 10, QFont.Weight.Bold))
        layout.addWidget(title)

        # plot
        self.pw = pg.PlotWidget(background="#ffffff")
        self.pw.setMinimumHeight(220)
        self.pw.setYRange(-0.05, 1.05)
        self.pw.setXRange(self.x_min, self.x_max)
        self.pw.getAxis("left").setWidth(30)
        _style_axes(self.pw)
        layout.addWidget(self.pw)

        self.curves: dict[str, pg.PlotDataItem] = {}
        for i, label in enumerate(self.labels):
            color = pg.mkColor(COLORS[i % len(COLORS)])
            pen   = pg.mkPen(color=color, width=2)
            ys    = np.array([self.fuzzify(x)[label] for x in self.xs])
            curve = self.pw.plot(self.xs, ys, pen=pen, name=label)
            self.curves[label] = curve

        self.cursor = pg.InfiniteLine(
            pos=self.x_min, angle=90,
            pen=pg.mkPen(color="#333333", width=1, style=Qt.PenStyle.DashLine)
        )
        self.pw.addItem(self.cursor)
        self.pw.addLegend(offset=(5, 5))

        # slider
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, self.SLIDER_STEPS)
        self.slider.setValue(0)
        self.slider.setTracking(True)
        layout.addWidget(self.slider)

        # text box
        tb_row = QHBoxLayout()
        self.textbox = QLineEdit(f"{self.x_min:.2f}")
        self.textbox.setValidator(
            QDoubleValidator(self.x_min, self.x_max, 4, self.textbox)
        )
        self.textbox.setMaximumWidth(90)
        self.textbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tb_row.addStretch()
        tb_row.addWidget(QLabel("Value:"))
        tb_row.addWidget(self.textbox)
        tb_row.addStretch()
        layout.addLayout(tb_row)

        # per-label mu display
        self.legend_items: list[QLabel] = []
        leg_row = QHBoxLayout()
        leg_row.setSpacing(10)
        for i, label in enumerate(self.labels):
            color = COLORS[i % len(COLORS)]
            lbl = QLabel(f"<font color='{color}'>{label}: -</font>")
            lbl.setFont(QFont("Monospace", 9))
            self.legend_items.append(lbl)
            leg_row.addWidget(lbl)
        layout.addLayout(leg_row)

        self.slider.valueChanged.connect(self._slider_moved)
        self.textbox.returnPressed.connect(self._text_submitted)
        self.textbox.editingFinished.connect(self._text_submitted)

        self.on_value_changed = None   # set by MamdaniWindow

    # helpers

    def _slider_to_value(self, slider_int: int) -> float:
        raw = self.x_min + slider_int / self.SLIDER_STEPS * (self.x_max - self.x_min)
        if self.step:
            raw = round(raw / self.step) * self.step
        return float(np.clip(raw, self.x_min, self.x_max))

    def _value_to_slider(self, value: float) -> int:
        return int(round(
            (value - self.x_min) / (self.x_max - self.x_min) * self.SLIDER_STEPS
        ))

    # event handlers

    def _slider_moved(self, _):
        if self._building:
            return
        value = self._slider_to_value(self.slider.value())
        self._building = True
        self.textbox.setText(f"{value:.4f}")
        self._building = False
        self._emit(value)

    def _text_submitted(self):
        if self._building:
            return
        try:
            value = float(self.textbox.text().replace(",", "."))
            value = float(np.clip(value, self.x_min, self.x_max))
        except ValueError:
            return
        self._building = True
        self.slider.setValue(self._value_to_slider(value))
        self._building = False
        self._emit(value)

    def _emit(self, value: float):
        self.update_display(value)
        if self.on_value_changed:
            self.on_value_changed(value)

    # public

    def get_value(self) -> float:
        return self._slider_to_value(self.slider.value())

    def set_value_animated(self, value: float):
        """Called by the animation loop — moves slider/textbox without firing on_value_changed."""
        self._building = True
        self.slider.setValue(self._value_to_slider(value))
        self.textbox.setText(f"{value:.4f}")
        self._building = False
        self.update_display(value)

    def animated_value_at(self, t: float) -> float:
        """
        Sine wave mapped onto [anim_min, anim_max].
        phase offset shifts the wave start in time (seconds).
        """
        phase = 2.0 * math.pi * self.anim_speed * (t - self.anim_offset)
        frac  = 0.5 + 0.5 * math.sin(phase)   # 0 … 1
        return self.anim_min + frac * (self.anim_max - self.anim_min)

    def update_display(self, x: float):
        self.cursor.setValue(x)
        mu = self.fuzzify(x)
        for i, label in enumerate(self.labels):
            color = COLORS[i % len(COLORS)]
            self.legend_items[i].setText(
                f"<font color='{color}'>{label}: {mu[label]:.2f}</font>"
            )


#  OUTPUT PANEL

class OutputPanel(QWidget):
    """
    Output plot:
      - faint dotted outline  = full uncapped membership shape
      - solid filled area     = membership capped at rule activation strength
      - vertical lines        = defuzzification results
    """

    def __init__(self, system: dict, parent=None):
        super().__init__(parent)

        self.system     = system
        self.x_min, self.x_max = system["output"]["range"]
        self.xs         = np.linspace(self.x_min, self.x_max, 500)
        fuzzify_out     = system["output"]["fuzzify"]
        self.out_labels = list(fuzzify_out(self.xs[0]).keys())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        title = QLabel(system["output"]["name"])
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Sans", 10, QFont.Weight.Bold))
        layout.addWidget(title)

        self.pw = pg.PlotWidget(background="#ffffff")
        self.pw.setMinimumHeight(250)
        self.pw.setYRange(-0.05, 1.05)
        self.pw.setXRange(self.x_min, self.x_max)
        _style_axes(self.pw)
        layout.addWidget(self.pw)

        zero = np.zeros(len(self.xs))

        self._base_ys: dict[str, np.ndarray] = {}
        for label in self.out_labels:
            full_mu = fuzzify_out(self.xs, {label: 1.0})
            self._base_ys[label] = np.asarray(full_mu[label], dtype=float)

        self.outline_curves: dict[str, pg.PlotDataItem] = {}
        self.fill_curves:    dict[str, pg.PlotDataItem] = {}

        for i, label in enumerate(self.out_labels):
            base_color = pg.mkColor(COLORS[i % len(COLORS)])

            outline_color = pg.mkColor(base_color)
            outline_color.setAlpha(130)
            outline = self.pw.plot(
                self.xs, self._base_ys[label],
                pen=pg.mkPen(color=outline_color, width=1,
                             style=Qt.PenStyle.DotLine),
                name=label,
            )
            self.outline_curves[label] = outline

            fill_color = pg.mkColor(base_color)
            fill_color.setAlpha(100)
            filled = pg.PlotDataItem(self.xs, zero.copy())
            filled.setFillLevel(0)
            filled.setBrush(pg.mkBrush(fill_color))
            filled.setPen(pg.mkPen(color=base_color, width=2))
            self.pw.addItem(filled)
            self.fill_curves[label] = filled

        self.defuzz_lines:   dict[str, pg.InfiniteLine] = {}
        self.method_visible: dict[str, bool] = {}

        for i, method in enumerate(system["defuzzify"]):
            name  = method["name"]
            color = DEFUZZ_COLORS[i % len(DEFUZZ_COLORS)]
            line  = pg.InfiniteLine(
                pos=(self.x_min + self.x_max) / 2,
                angle=90,
                pen=pg.mkPen(color=color, width=2),
                label=name,
                labelOpts={"color": color, "position": 0.9,
                           "rotateAxis": (1, 0)},
            )
            self.pw.addItem(line)
            self.defuzz_lines[name] = line
            self.method_visible[name] = True

    def update(self, inputs: list) -> tuple[dict, dict]:
        caps = self.system["rules"](inputs)

        for label in self.out_labels:
            cap    = caps.get(label, 1.0)
            capped = np.minimum(self._base_ys[label], cap)
            self.fill_curves[label].setData(self.xs, capped)

        results = {}
        for method in self.system["defuzzify"]:
            name  = method["name"]
            value = method["function"](inputs, *self.system["output"]["range"])
            results[name] = value
            self.defuzz_lines[name].setValue(value)

        return caps, results

    def set_method_visible(self, name: str, visible: bool):
        self.method_visible[name] = visible
        self.defuzz_lines[name].setVisible(visible)


#  SIDE PANEL  (checkboxes + results)

class SidePanel(QWidget):

    def __init__(self, system: dict, output_panel: OutputPanel, parent=None):
        super().__init__(parent)

        self.system       = system
        self.output_panel = output_panel

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        cb_group  = QGroupBox("Defuzzification methods")
        cb_layout = QVBoxLayout(cb_group)
        self.checkboxes: dict[str, QCheckBox] = {}

        for i, method in enumerate(system["defuzzify"]):
            name  = method["name"]
            color = DEFUZZ_COLORS[i % len(DEFUZZ_COLORS)]

            row = QHBoxLayout()
            row.setSpacing(6)

            swatch = QLabel()
            swatch.setFixedSize(14, 14)
            swatch.setStyleSheet(
                f"background-color: {color}; border-radius: 2px;"
            )
            row.addWidget(swatch)

            cb = QCheckBox(name)
            cb.setChecked(True)
            cb.stateChanged.connect(
                lambda state, n=name: self._toggle(n, state)
            )
            row.addWidget(cb)
            row.addStretch()

            cb_layout.addLayout(row)
            self.checkboxes[name] = cb

        layout.addWidget(cb_group)

        res_group  = QGroupBox("Results")
        res_layout = QVBoxLayout(res_group)
        self.result_label = QLabel("-")
        self.result_label.setFont(QFont("Monospace", 9))
        self.result_label.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self.result_label.setWordWrap(True)
        res_layout.addWidget(self.result_label)
        layout.addWidget(res_group)
        layout.addStretch()

    def _toggle(self, name: str, state: int):
        visible = state == Qt.CheckState.Checked.value
        self.output_panel.set_method_visible(name, visible)

    def update_results(self, caps: dict, results: dict):
        lines = ["<b>Rule activations</b>"]
        for k, v in caps.items():
            lines.append(f"&nbsp;&nbsp;{k:15s} {v:.3f}")
        lines.append("")
        lines.append("<b>Defuzzification</b>")
        for name, value in results.items():
            if self.output_panel.method_visible[name]:
                lines.append(f"&nbsp;&nbsp;{name:15s} {value:.3f}")
        self.result_label.setText("<br>".join(lines))


#  MAIN WINDOW

class MamdaniWindow(QMainWindow):

    def __init__(self, system: dict):
        super().__init__()
        self.system = system
        self.setWindowTitle("Mamdani Fuzzy System Visualizer")
        self.resize(1280, 780)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # input panels
        top = QHBoxLayout()
        top.setSpacing(12)
        self.input_panels: list[MembershipPanel] = []

        for inp in system["inputs"]:
            panel = MembershipPanel(inp)
            panel.on_value_changed = self._any_input_changed
            top.addWidget(panel)
            self.input_panels.append(panel)

        root.addLayout(top, stretch=3)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        root.addWidget(sep)

        # bottom row
        bot = QHBoxLayout()
        bot.setSpacing(12)

        self.output_panel = OutputPanel(system)
        bot.addWidget(self.output_panel, stretch=4)

        self.side_panel = SidePanel(system, self.output_panel)
        self.side_panel.setMaximumWidth(260)
        bot.addWidget(self.side_panel, stretch=1)

        root.addLayout(bot, stretch=2)

        # animate button
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self._animate_btn = QPushButton("▶  Animate")
        self._animate_btn.setFixedWidth(130)
        self._animate_btn.setCheckable(True)
        self._animate_btn.setStyleSheet("""
            QPushButton {
                font-size: 12px;
                padding: 5px 12px;
                border: 1px solid #aaa;
                border-radius: 4px;
                background: #f5f5f5;
            }
            QPushButton:checked {
                background: #d0eaff;
                border-color: #3a8fd6;
                color: #1a5fa8;
                font-weight: bold;
            }
            QPushButton:hover { background: #e8e8e8; }
            QPushButton:checked:hover { background: #bddeff; }
        """)
        self._animate_btn.toggled.connect(self._toggle_animation)
        btn_row.addWidget(self._animate_btn)
        btn_row.addStretch()
        root.addLayout(btn_row)

        # timers
        # debounce timer for manual slider input
        self._pending  = False
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(16)
        self._debounce.timeout.connect(self._do_update)

        # animation timer + high-res elapsed clock
        self._elapsed   = QElapsedTimer()
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(ANIM_TICK_MS)
        self._anim_timer.timeout.connect(self._anim_tick)

        # disable button if no inputs have animation config
        self._has_animated = any(
            p.anim_speed is not None for p in self.input_panels
        )
        if not self._has_animated:
            self._animate_btn.setEnabled(False)
            self._animate_btn.setToolTip(
                'No inputs have an "animate" key defined in the system config.'
            )

        self._do_update()

    # manual input path

    def _any_input_changed(self, _):
        if self._anim_timer.isActive():
            return   # ignore manual drags while animating
        if not self._pending:
            self._pending = True
            self._debounce.start()

    def _do_update(self):
        self._pending = False
        inputs = [p.get_value() for p in self.input_panels]
        caps, results = self.output_panel.update(inputs)
        self.side_panel.update_results(caps, results)

    # animation path

    def _toggle_animation(self, on: bool):
        if on:
            self._animate_btn.setText("⏹  Stop")
            self._elapsed.start()
            self._anim_timer.start()
        else:
            self._anim_timer.stop()
            self._animate_btn.setText("▶  Animate")
            self._do_update()

    def _anim_tick(self):
        t = self._elapsed.elapsed() / 1000.0   # seconds

        inputs = []
        for panel in self.input_panels:
            if panel.anim_speed is not None:
                value = panel.animated_value_at(t)
                panel.set_value_animated(value)
                inputs.append(value)
            else:
                inputs.append(panel.get_value())

        caps, results = self.output_panel.update(inputs)
        self.side_panel.update_results(caps, results)


#  PUBLIC ENTRY POINT

def visualize(system: dict):
    app = QApplication.instance() or QApplication(sys.argv)
    win = MamdaniWindow(system)
    win.show()
    sys.exit(app.exec())