from my_fuzzy_sugeno import (
    fuzzify_eiles_ilgis,
    fuzzify_tp_atvykimo_daznumas,
    fuzzify_pp_poreikis,
    find_time,
)

system = {
    "inputs": [
        {
            "name": "Queue Length",
            "range": (0, 15),
            "step": 0.1,
            "fuzzify": fuzzify_eiles_ilgis,
            "animate": {
                "speed": 0.1,
                "offset": 0.0,
            },
        },
        {
            "name": "Arrival Rate",
            "range": (0, 10),
            "step": 0.1,
            "fuzzify": fuzzify_tp_atvykimo_daznumas,
            "animate": {
                "speed": 0.12,
                "offset": 2.0,
            },
        },
        {
            "name": "Pedestrian Demand",
            "range": (0, 10),
            "step": 0.1,
            "fuzzify": fuzzify_pp_poreikis,
            "animate": {
                "speed": 0.14,
                "offset": 4.0,
            },
        },
    ],

    "output": {
        "name": "Green Light Duration",
        "unit": "s",
    },

    "rules": lambda inputs: find_time(*inputs),

    "rule_labels": [
        "R1",
        "R2",
        "R3",
        "R4",
        "R5",
        "R6",
    ],
}

from sugeno_visualizer_pyqt import visualize    # pip install PyQt6 pyqtgraph numpy
visualize(system)