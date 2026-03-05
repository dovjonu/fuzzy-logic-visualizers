def left(x, a, b):
    if x <= a:
        return 1.0
    if x >= b:
        return 0.0
    return (b - x) / (b - a)

def right(x, a, b):
    if x <= a:
        return 0.0
    if x >= b:
        return 1.0
    return (x - a) / (b - a)

def middle(x, a, b, c, d):
    if x <= a or x >= d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if a < x < b:
        return (x - a) / (b - a)
    return (d - x) / (d - c)



def fuzzify_eiles_ilgis(x) -> dict[str, float]:
    return {
        "Short": left(x, 2, 5),
        "Medium": middle(x, 3, 6, 10, 11),
        "Long": right(x, 9, 15),
    }

def fuzzify_tp_atvykimo_daznumas(x) -> dict[str, float]:
    return {
        "Low": left(x, 3, 5),
        "Medium": middle(x, 3, 5, 7, 9),
        "High": right(x, 6, 8),
    }

def fuzzify_pp_poreikis(x) -> dict[str, float]:
    return {
        "Low": left(x, 3, 4),
        "Medium": middle(x, 2, 4, 6, 8),
        "High": right(x, 5, 8),
    }

def find_time(q_x, arr_x, ped_x):
    q = fuzzify_eiles_ilgis(q_x)
    arr = fuzzify_tp_atvykimo_daznumas(arr_x)
    ped = fuzzify_pp_poreikis(ped_x)

    w = []
    f = []

    # Rule 1: IF Q=Long AND Arr=High THEN z₁ = 12 + 0.05·Q + 0.03·Arr
    w.append(min(q["Long"], arr["High"]))
    f.append(12 + 0.05*q_x + 0.03*arr_x)

    # Rule 2: IF Ped=High THEN z₂ = 2
    w.append(ped["High"])
    f.append(2)

    # Rule 3: IF Q=Medium AND Arr=Medium THEN z₃ = 6 + 0.02·Q
    w.append(min(q["Medium"], arr["Medium"]))
    f.append(6 + 0.02*q_x)

    # Rule 4: IF Q=Short AND Arr=Low THEN z₄ = 0
    w.append(min(q["Short"], arr["Low"]))
    f.append(0)

    # Rule 5: IF Ped=Low AND Arr=High THEN z₅ = 8 + 0.03·Arr − 0.02·Ped
    w.append(min(ped["Low"], arr["High"]))
    f.append(8 + 0.03*arr_x - 0.02*ped_x)

    # General policy: z₆ = 3 + 0.04·Q + 0.02·Arr − 0.03·Ped
    w.append(1.0)
    f.append(3 + 0.04*q_x + 0.02*arr_x - 0.03*ped_x)


    w_sum = 0
    w_x_sum = 0

    for i in range(len(w)):
        w_sum += w[i]
        w_x_sum += w[i] * f[i]

    return w_x_sum / w_sum, w, f