import numpy as np

# Vectorized membership functions

def left(x, a, b):
    x = np.asarray(x, dtype=float)
    return np.where(x <= a, 1.0, np.where(x >= b, 0.0, (b - x) / (b - a)))

def right(x, a, b):
    x = np.asarray(x, dtype=float)
    return np.where(x <= a, 0.0, np.where(x >= b, 1.0, (x - a) / (b - a)))

def middle(x, a, b, c, d):
    x = np.asarray(x, dtype=float)
    rise = np.where(x <= a, 0.0, np.where(x < b, (x - a) / (b - a), 1.0))
    fall = np.where(x >= d, 0.0, np.where(x > c, (d - x) / (d - c), 1.0))
    return np.minimum(rise, fall)


# Fuzzification

def fuzzify_atstumas(x) -> dict:
    return {
        "Arti":      left(x, 7.0, 15.0),
        "Vidutinis": middle(x, 12.0, 18.0, 30.0, 40.0),
        "Tolimas":   right(x, 35.0, 58.0),
    }

def fuzzify_kreivumas(x) -> dict:
    return {
        "Tiesus":    left(x, 3, 5),
        "Vidutinis": middle(x, 3, 5, 7, 9),
        "Staigus":   right(x, 6, 8),
    }

def fuzzify_intensyvumas(x) -> dict:
    return {
        "Mazas":     left(x, 3, 4),
        "Vidutinis": middle(x, 2, 4, 6, 8),
        "Didelis":   right(x, 5, 8),
    }


# Rules

def greitis_rules(inputs) -> dict:
    atstumas_x, kreivumas_x, intensyvumas_x = inputs
    atstumas     = fuzzify_atstumas(atstumas_x)
    kreivumas    = fuzzify_kreivumas(kreivumas_x)
    intensyvumas = fuzzify_intensyvumas(intensyvumas_x)

    greitis_letas = max(
        min(atstumas["Arti"], max(1 - intensyvumas["Mazas"], kreivumas["Staigus"])),
        min(atstumas["Vidutinis"], kreivumas["Staigus"], intensyvumas["Didelis"]))

    greitis_pastovus = max(
        min(atstumas["Tolimas"], kreivumas["Staigus"], 1 - intensyvumas["Mazas"]),
        min(
            atstumas["Vidutinis"],
            max(
                min(intensyvumas["Didelis"], 1 - kreivumas["Staigus"]),
                min(kreivumas["Vidutinis"], intensyvumas["Vidutinis"]),
                min(kreivumas["Staigus"], 1 - intensyvumas["Didelis"]))),
        min(atstumas["Arti"], intensyvumas["Mazas"], 1 - kreivumas["Staigus"]))

    greitis_greitas = max(
        min(
            atstumas["Tolimas"],
            max(
                min(intensyvumas["Didelis"], 1 - kreivumas["Staigus"]),
                min(intensyvumas["Vidutinis"], kreivumas["Vidutinis"]),
                min(intensyvumas["Mazas"], kreivumas["Staigus"]))),
        min(
            atstumas["Vidutinis"],
            max(
                min(kreivumas["Tiesus"], 1 - intensyvumas["Didelis"]),
                min(kreivumas["Vidutinis"], intensyvumas["Mazas"]))))

    greitis_labai_greitas = min(
        atstumas["Tolimas"],
        1 - kreivumas["Staigus"],
        1 - intensyvumas["Didelis"],
        1 - min(kreivumas["Vidutinis"], intensyvumas["Vidutinis"]))

    return {
        "Letas":        greitis_letas,
        "Pastovus":     greitis_pastovus,
        "Greitas":      greitis_greitas,
        "Labai greitas": greitis_labai_greitas,
    }


# Output membership

def fuzzify_greitis(x, caps=None):
    if caps is None:
        caps = {}
    return {
        "Letas":        np.minimum(left(x, 20, 30),          caps.get("Letas", 1.0)),
        "Pastovus":     np.minimum(middle(x, 12, 30, 40, 45), caps.get("Pastovus", 1.0)),
        "Greitas":      np.minimum(middle(x, 40, 50, 60, 65), caps.get("Greitas", 1.0)),
        "Labai greitas": np.minimum(right(x, 62, 80),         caps.get("Labai greitas", 1.0)),
    }


# Defuzzification

def _build_agg(inputs, start, end):
    xs = np.linspace(start, end, 500)
    caps = greitis_rules(inputs)
    mu_dict = fuzzify_greitis(xs, caps)
    agg = np.max(np.stack(list(mu_dict.values()), axis=0), axis=0)
    return xs, agg

def find_cog(inputs, start, end):
    xs, agg = _build_agg(inputs, start, end)
    total = np.trapezoid(agg, xs)
    return float(np.trapezoid(agg * xs, xs) / total) if total > 0 else float((start + end) / 2)

def find_som(inputs, start, end):
    xs, agg = _build_agg(inputs, start, end)
    return float(xs[np.argmax(agg)])

def find_lom(inputs, start, end):
    xs, agg = _build_agg(inputs, start, end)
    indices = np.where(agg >= agg.max() - 1e-9)[0]
    return float(xs[indices[-1]])

def find_mom(inputs, start, end):
    xs, agg = _build_agg(inputs, start, end)
    indices = np.where(agg >= agg.max() - 1e-9)[0]
    return float(xs[(indices[0] + indices[-1]) // 2])


# System definition

system = {
    "name": "mamdani_system1",

    "inputs": [
        {
            "name": "Atstumas",
            "range": (0, 70),
            "step": 0.5,
            "fuzzify": fuzzify_atstumas,
            "animate": {
                "speed": 0.1,
                "offset": 0.0,
            }
        },
        {
            "name": "Kreivumas",
            "range": (0, 10),
            "step": 0.1,
            "fuzzify": fuzzify_kreivumas,
            "animate": {
                "speed": 0.12,
                "offset": 2.0,
            }
        },
        {
            "name": "Intensyvumas",
            "range": (0, 10),
            "step": 0.1,
            "fuzzify": fuzzify_intensyvumas,
            "animate": {
                "speed": 0.14,
                "offset": 4.0,
            }
        },
    ],

    "output": {
        "name": "Greitis",
        "range": (0, 90),
        "fuzzify": fuzzify_greitis,
    },

    "rules": greitis_rules,

    "defuzzify": [
        {"name": "COG", "function": find_cog},
        {"name": "SOM", "function": find_som},
        {"name": "LOM", "function": find_lom},
        {"name": "MOM", "function": find_mom},
    ],
}


#from mamdani_visualizer_matplotlib import visualize  # pip install matplotlib numpy
from visualizer.mamdani.mamdani_visualizer_pyqt import visualize       # pip install PyQt6 pyqtgraph numpy
visualize(system)