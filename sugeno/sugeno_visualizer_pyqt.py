import sys
import math
import numpy as np

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider, QLineEdit, QGroupBox, QFrame, QPushButton,
)
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer
from PyQt6.QtGui import QDoubleValidator, QFont

import pyqtgraph as pg
from pyqtgraph import BarGraphItem

pg.setConfigOptions(antialias=True, useOpenGL=True)


# shared style helpers

def _style_axes(pw):
    for axis in ("left", "bottom", "right", "top"):
        ax = pw.getAxis(axis)
        ax.setPen(pg.mkPen(color="#555555"))
        ax.setTextPen(pg.mkPen(color="#333333"))
    pw.showGrid(x=False, y=True, alpha=0.35)


COLORS = [
    "#c0392b", "#27ae60", "#d68910", "#7d3c98",
    "#148f77", "#1a5276", "#ca6f1e", "#880e4f",
]

ANIM_TICK_MS = 16

BAR_W_COLOR  = "#2980b9"   # blue  – firing strength w
BAR_WF_COLOR = "#27ae60"   # green – contribution w*f


#  INPUT PANEL

class MembershipPanel(QWidget):
    SLIDER_STEPS = 2000

    def __init__(self, system_input: dict, parent=None):
        super().__init__(parent)

        self.fuzzify = system_input["fuzzify"]
        self.x_min, self.x_max = system_input["range"]
        self.step = system_input.get("step", None)
        self.name = system_input["name"]

        anim = system_input.get("animate", None)
        if anim is not None:
            self.anim_speed  = float(anim.get("speed",  1.0))
            self.anim_offset = float(anim.get("offset", 0.0))
            self.anim_min    = float(anim.get("min",    self.x_min))
            self.anim_max    = float(anim.get("max",    self.x_max))
        else:
            self.anim_speed = None

        self._building = False
        self.xs     = np.linspace(self.x_min, self.x_max, 400)
        self.labels = list(self.fuzzify(self.xs[0]).keys())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        anim_marker = "  ~" if anim is not None else ""
        title = QLabel(f"{self.name}  [{self.x_min}, {self.x_max}]{anim_marker}")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Sans", 10, QFont.Weight.Bold))
        layout.addWidget(title)

        self.pw = pg.PlotWidget(background="#ffffff")
        self.pw.setMinimumHeight(220)
        self.pw.setYRange(-0.05, 1.05)
        self.pw.setXRange(self.x_min, self.x_max)
        self.pw.getAxis("left").setWidth(30)
        _style_axes(self.pw)
        self.pw.showGrid(x=True, y=True, alpha=0.35)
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

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, self.SLIDER_STEPS)
        self.slider.setValue(0)
        self.slider.setTracking(True)
        layout.addWidget(self.slider)

        tb_row = QHBoxLayout()
        self.textbox = QLineEdit(f"{self.x_min:.2f}")
        self.textbox.setValidator(QDoubleValidator(self.x_min, self.x_max, 4, self.textbox))
        self.textbox.setMaximumWidth(90)
        self.textbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tb_row.addStretch()
        tb_row.addWidget(QLabel("Value:"))
        tb_row.addWidget(self.textbox)
        tb_row.addStretch()
        layout.addLayout(tb_row)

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

        self.on_value_changed = None

    def _slider_to_value(self, slider_int: int) -> float:
        raw = self.x_min + slider_int / self.SLIDER_STEPS * (self.x_max - self.x_min)
        if self.step:
            raw = round(raw / self.step) * self.step
        return float(np.clip(raw, self.x_min, self.x_max))

    def _value_to_slider(self, value: float) -> int:
        return int(round(
            (value - self.x_min) / (self.x_max - self.x_min) * self.SLIDER_STEPS
        ))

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

    def get_value(self) -> float:
        return self._slider_to_value(self.slider.value())

    def set_value_animated(self, value: float):
        self._building = True
        self.slider.setValue(self._value_to_slider(value))
        self.textbox.setText(f"{value:.4f}")
        self._building = False
        self.update_display(value)

    def animated_value_at(self, t: float) -> float:
        phase = 2.0 * math.pi * self.anim_speed * (t - self.anim_offset)
        frac  = 0.5 + 0.5 * math.sin(phase)
        return self.anim_min + frac * (self.anim_max - self.anim_min)

    def update_display(self, x: float):
        self.cursor.setValue(x)
        mu = self.fuzzify(x)
        for i, label in enumerate(self.labels):
            color = COLORS[i % len(COLORS)]
            self.legend_items[i].setText(
                f"<font color='{color}'>{label}: {mu[label]:.2f}</font>"
            )


#  SUGENO OUTPUT PANEL
#  Left plot  – grouped bar chart: w (firing strength) and w*f (contribution)
#  Right area – large crisp output number + rule detail text

class SugenoOutputPanel(QWidget):

    def __init__(self, system: dict, parent=None):
        super().__init__(parent)

        self.system      = system
        self.rule_labels = system.get("rule_labels", None)
        output_cfg       = system["output"]
        self.out_name    = output_cfg["name"]
        self.out_unit    = output_cfg.get("unit", "")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(12)

        # left: bar chart
        bar_widget = QWidget()
        bar_layout = QVBoxLayout(bar_widget)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_layout.setSpacing(2)

        bar_title = QLabel("Rule Strengths  (w  and  w·f)")
        bar_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bar_title.setFont(QFont("Sans", 10, QFont.Weight.Bold))
        bar_layout.addWidget(bar_title)

        self.pw = pg.PlotWidget(background="#ffffff")
        self.pw.setMinimumHeight(220)
        _style_axes(self.pw)

        # left y-axis: w (0…1)
        self.pw.setLabel("left", "w", color="#2980b9")
        self.pw.getAxis("left").setPen(pg.mkPen(color="#2980b9"))
        self.pw.getAxis("left").setTextPen(pg.mkPen(color="#2980b9"))

        # right y-axis: w*f — use a ViewBox overlay
        self.vb2 = pg.ViewBox()
        self.pw.scene().addItem(self.vb2)
        self.pw.getAxis("right").linkToView(self.vb2)
        self.pw.getAxis("right").setLabel("w·f", color="#27ae60")
        self.pw.getAxis("right").setPen(pg.mkPen(color="#27ae60"))
        self.pw.getAxis("right").setTextPen(pg.mkPen(color="#27ae60"))
        self.vb2.setXLink(self.pw.plotItem)

        def _sync_vb2():
            self.vb2.setGeometry(self.pw.plotItem.vb.sceneBoundingRect())
        self.pw.plotItem.vb.sigResized.connect(_sync_vb2)

        bar_layout.addWidget(self.pw)

        # legend row under bar chart
        legend_row = QHBoxLayout()
        legend_row.setSpacing(16)
        for color, label in [(BAR_W_COLOR, "w  (firing strength)"),
                              (BAR_WF_COLOR, "w·f  (contribution)")]:
            swatch = QLabel()
            swatch.setFixedSize(12, 12)
            swatch.setStyleSheet(f"background-color:{color}; border-radius:2px;")
            lbl = QLabel(label)
            lbl.setFont(QFont("Sans", 9))
            legend_row.addWidget(swatch)
            legend_row.addWidget(lbl)
        legend_row.addStretch()
        bar_layout.addLayout(legend_row)

        layout.addWidget(bar_widget, stretch=3)

        # right: result + rule detail
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(8, 8, 8, 8)
        right_layout.setSpacing(8)

        # big output number
        out_group = QGroupBox(self.out_name)
        out_group.setFont(QFont("Sans", 10, QFont.Weight.Bold))
        out_inner = QVBoxLayout(out_group)

        self.output_value_label = QLabel("–")
        self.output_value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.output_value_label.setFont(QFont("Sans", 28, QFont.Weight.Bold))
        self.output_value_label.setStyleSheet("color: #1a5276;")
        out_inner.addWidget(self.output_value_label)
        right_layout.addWidget(out_group)

        # rule detail text
        detail_group = QGroupBox("Rule detail")
        detail_inner = QVBoxLayout(detail_group)
        self.detail_label = QLabel("–")
        self.detail_label.setFont(QFont("Monospace", 9))
        self.detail_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.detail_label.setWordWrap(True)
        detail_inner.addWidget(self.detail_label)
        right_layout.addWidget(detail_group)
        right_layout.addStretch()

        right_widget.setMaximumWidth(280)
        layout.addWidget(right_widget, stretch=1)

        # bar items — created once, resized on update
        # We won't know n_rules until first update; initialise empty.
        self._bar_w:  BarGraphItem | None = None
        self._bar_wf: BarGraphItem | None = None
        self._n_rules = 0

    def _ensure_bars(self, n: int):
        """Create or recreate bar items when rule count is first known."""
        if n == self._n_rules:
            return
        self._n_rules = n

        # remove old bars
        if self._bar_w is not None:
            self.pw.removeItem(self._bar_w)
        if self._bar_wf is not None:
            self.vb2.removeItem(self._bar_wf)

        xs = np.arange(n, dtype=float)
        self._bar_w  = BarGraphItem(x=xs - 0.2, height=np.zeros(n),
                                    width=0.35, brush=BAR_W_COLOR)
        self._bar_wf = BarGraphItem(x=xs + 0.2, height=np.zeros(n),
                                    width=0.35, brush=BAR_WF_COLOR)
        self.pw.addItem(self._bar_w)
        self.vb2.addItem(self._bar_wf)

        # x-axis ticks
        labels = self.rule_labels if self.rule_labels else [f"R{i+1}" for i in range(n)]
        ticks = [(i, labels[i]) for i in range(n)]
        self.pw.getAxis("bottom").setTicks([ticks])

        self.pw.setXRange(-0.6, n - 0.4)
        self.pw.setYRange(0, 1.05)

    def update(self, inputs: list):
        z, w, f = self.system["rules"](inputs)
        n = len(w)
        self._ensure_bars(n)

        w_arr  = np.array(w,  dtype=float)
        wf_arr = np.array([wi * fi for wi, fi in zip(w, f)], dtype=float)

        self._bar_w.setOpts(height=w_arr)
        self._bar_wf.setOpts(height=wf_arr)

        # auto-scale right axis to w*f range
        wf_max = max(wf_arr.max(), 0.1)
        self.vb2.setYRange(0, wf_max * 1.1)

        # big number
        unit = f" {self.out_unit}" if self.out_unit else ""
        self.output_value_label.setText(f"{z:.3f}{unit}")

        # rule detail
        labels = self.rule_labels if self.rule_labels else [f"R{i+1}" for i in range(n)]
        lines = ["<b>Rule&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; w &nbsp;&nbsp;&nbsp;&nbsp;f &nbsp;&nbsp;&nbsp;&nbsp;w·f</b>"]
        for i in range(n):
            wf = w[i] * f[i]
            lines.append(
                f"&nbsp;{labels[i]:6s}  {w[i]:5.3f}  {f[i]:6.2f}  {wf:6.3f}"
            )
        self.detail_label.setText("<br>".join(lines))

        return z, w, f


#  MAIN WINDOW

class SugenoWindow(QMainWindow):

    def __init__(self, system: dict):
        super().__init__()
        self.system = system
        self.setWindowTitle("Sugeno Fuzzy System Visualizer")
        self.resize(1280, 780)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # input panels (top row)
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

        # output panel (bottom)
        self.output_panel = SugenoOutputPanel(system)
        root.addWidget(self.output_panel, stretch=2)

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
        self._pending  = False
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(16)
        self._debounce.timeout.connect(self._do_update)

        self._elapsed    = QElapsedTimer()
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(ANIM_TICK_MS)
        self._anim_timer.timeout.connect(self._anim_tick)

        has_anim = any(p.anim_speed is not None for p in self.input_panels)
        if not has_anim:
            self._animate_btn.setEnabled(False)
            self._animate_btn.setToolTip(
                'No inputs have an "animate" key defined in the system config.'
            )

        self._do_update()

    # manual update

    def _any_input_changed(self, _):
        if self._anim_timer.isActive():
            return
        if not self._pending:
            self._pending = True
            self._debounce.start()

    def _do_update(self):
        self._pending = False
        inputs = [p.get_value() for p in self.input_panels]
        self.output_panel.update(inputs)

    # animation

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
        t = self._elapsed.elapsed() / 1000.0
        inputs = []
        for panel in self.input_panels:
            if panel.anim_speed is not None:
                value = panel.animated_value_at(t)
                panel.set_value_animated(value)
                inputs.append(value)
            else:
                inputs.append(panel.get_value())
        self.output_panel.update(inputs)


#  PUBLIC ENTRY POINT

def visualize(system: dict):
    app = QApplication.instance() or QApplication(sys.argv)
    win = SugenoWindow(system)
    win.show()
    sys.exit(app.exec())