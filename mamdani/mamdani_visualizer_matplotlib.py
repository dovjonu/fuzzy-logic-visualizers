import matplotlib
matplotlib.use("TkAgg")

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.widgets import Slider, TextBox, CheckButtons
import numpy as np


# INPUT PANEL

class MembershipPlot:

    def __init__(self, fig, system_input, x_pos):

        name = f"{system_input['name']} [{system_input['range'][0]}, {system_input['range'][1]}]"
        fuzzify = system_input["fuzzify"]
        x_min, x_max = system_input["range"]

        self.fuzzify = fuzzify
        self.step = system_input.get("step", None)

        self.ax_title = fig.add_axes([x_pos, 0.92, 0.25, 0.04])
        self.ax_plot = fig.add_axes([x_pos, 0.62, 0.25, 0.30])
        self.ax_slider = fig.add_axes([x_pos, 0.57, 0.25, 0.03])
        self.ax_input = fig.add_axes([x_pos, 0.52, 0.25, 0.035])

        self.ax_title.axis("off")
        self.ax_title.text(0.5, 0.5, name, ha="center", va="center", fontsize=12)

        xs = np.linspace(x_min, x_max, 400)
        labels = list(fuzzify(xs[0]).keys())

        self.labels = labels
        self.xs = xs

        self.lines = {}

        for label in labels:
            ys = [fuzzify(x)[label] for x in xs]
            line, = self.ax_plot.plot(xs, ys, label=label)
            self.lines[label] = line

        self.cursor = self.ax_plot.axvline(x_min, linestyle="--", color="black")

        self.legend = self.ax_plot.legend(loc="best")

        self.ax_plot.set_ylim(-0.05, 1.05)
        self.ax_plot.grid(True, alpha=0.3)

        self.slider = Slider(self.ax_slider, "", x_min, x_max, valinit=x_min)

        self.textbox = TextBox(self.ax_input, "", initial=str(x_min))

        self.update(x_min)

    def update(self, x):

        self.cursor.set_xdata([x, x])

        mu = self.fuzzify(x)

        for text, label in zip(self.legend.get_texts(), self.labels):
            text.set_text(f"{label}: {mu[label]:.2f}")

        self.textbox.set_val(f"{x:.2f}")


# OUTPUT PANEL

class OutputPlot:

    def __init__(self, ax, system):

        self.ax = ax
        self.system = system

        x_min, x_max = system["output"]["range"]

        self.xs = np.linspace(x_min, x_max, 500)

        fuzzify_output = system["output"]["fuzzify"]

        labels = list(fuzzify_output(self.xs[0]).keys())

        # membership lines
        self.rule_lines = {}

        for label in labels:
            ys = [fuzzify_output(x)[label] for x in self.xs]
            line, = ax.plot(self.xs, ys, alpha=0.35, label=label)
            self.rule_lines[label] = line

        # pre-allocated Polygon for fill — updated in-place, no remove/recreate
        n = len(self.xs)
        self._poly_verts = np.zeros((2 * n, 2))
        self._poly_verts[:n, 0] = self.xs
        self._poly_verts[n:, 0] = self.xs[::-1]

        self.fill = Polygon(self._poly_verts, closed=True, color="tab:blue", alpha=0.35)
        ax.add_patch(self.fill)

        # defuzzification lines
        colors = ["red", "green", "orange", "purple", "brown", "cyan"]

        self.defuzz_lines = {}

        for i, method in enumerate(system["defuzzify"]):

            color = colors[i % len(colors)]

            line = ax.axvline(
                0,
                linewidth=2,
                color=color,
                label=method["name"]
            )

            self.defuzz_lines[method["name"]] = line

        # visibility state
        self.method_visible = {
            m["name"]: True for m in system["defuzzify"]
        }

        ax.set_ylim(-0.05, 1.05)
        ax.set_title(system["output"]["name"])
        ax.grid(True, alpha=0.3)

        # rule legend
        rule_handles = list(self.rule_lines.values())
        rule_labels = list(self.rule_lines.keys())

        self.rule_legend = ax.legend(rule_handles, rule_labels, loc="upper left")

        ax.add_artist(self.rule_legend)

        # defuzz legend
        def_handles = list(self.defuzz_lines.values())
        def_labels = list(self.defuzz_lines.keys())

        self.defuzz_legend = ax.legend(def_handles, def_labels, loc="upper right")

    def update(self, inputs):

        fuzzify_output = self.system["output"]["fuzzify"]

        caps = self.system["rules"](inputs)

        agg = []

        for x in self.xs:
            mu = fuzzify_output(x, caps)
            agg.append(max(mu.values()))

        # update polygon in-place
        n = len(self.xs)
        self._poly_verts[:n, 1] = agg
        self._poly_verts[n:, 1] = 0.0
        self.fill.set_xy(self._poly_verts)

        results = {}

        for method in self.system["defuzzify"]:

            name = method["name"]

            value = method["function"](inputs, *self.system["output"]["range"])

            results[name] = value

            self.defuzz_lines[name].set_xdata([value, value])

        return caps, results


# VISUALIZER

def visualize(system):

    fig = plt.figure(figsize=(14, 8))

    plots = []
    sliders = []
    textboxes = []

    # input panels
    for i, inp in enumerate(system["inputs"]):

        x_pos = 0.05 + i * 0.31

        plot = MembershipPlot(fig, inp, x_pos)

        plots.append(plot)
        sliders.append(plot.slider)
        textboxes.append(plot.textbox)

    # bottom layout
    ax_output = fig.add_axes([0.05, 0.10, 0.55, 0.35])

    ax_checkbox = fig.add_axes([0.62, 0.10, 0.12, 0.35])
    ax_results = fig.add_axes([0.75, 0.10, 0.20, 0.35])

    ax_results.axis("off")

    output_plot = OutputPlot(ax_output, system)

    # checkboxes
    labels = [m["name"] for m in system["defuzzify"]]

    checkbox = CheckButtons(ax_checkbox, labels, [True] * len(labels))

    # results panel text
    text_output = ax_results.text(
        0,
        1,
        "",
        fontsize=10,
        va="top",
        family="monospace"
    )

    # UPDATE FUNCTION

    _last_inputs = [None]

    def update(val):
        inputs = [
            round(s.val / p.step) * p.step if p.step else s.val
            for s, p in zip(sliders, plots)
        ]

        # snap didn't change anything — skip entirely
        if inputs == _last_inputs[0]:
            return
        _last_inputs[0] = inputs

        for plot, v in zip(plots, inputs):
            plot.update(v)

        caps, results = output_plot.update(inputs)

        text = "Rule activations\n"
        for k, v in caps.items():
            text += f"{k:15s}: {v:.3f}\n"
        text += "\nDefuzzification\n"
        for name, value in results.items():
            if output_plot.method_visible[name]:
                text += f"{name:15s}: {value:.3f}\n"

        text_output.set_text(text)
        fig.canvas.draw_idle()

    # CHECKBOX HANDLER

    def toggle(label):

        visible = not output_plot.method_visible[label]

        output_plot.method_visible[label] = visible

        # toggle vertical line
        line = output_plot.defuzz_lines[label]
        line.set_visible(visible)

        # toggle legend entry
        for txt, handle in zip(
                output_plot.defuzz_legend.get_texts(),
                output_plot.defuzz_legend.legend_handles):

            if txt.get_text() == label:
                txt.set_visible(visible)
                handle.set_visible(visible)

        _last_inputs[0] = None  # force recompute
        update(None)

    checkbox.on_clicked(toggle)

    # slider events
    for slider in sliders:
        slider.on_changed(update)

    # textbox events
    for textbox, slider in zip(textboxes, sliders):

        def submit(text, slider=slider):

            try:
                value = float(text)

                if slider.valmin <= value <= slider.valmax:
                    slider.set_val(value)

            except:
                pass

        textbox.on_submit(submit)

    update(None)

    plt.show()