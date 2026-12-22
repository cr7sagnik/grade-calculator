"""Grade formulas. Pure Python, so a GUI or API can reuse them."""
import math

GRADES = {"O": 10, "E": 9, "A": 8, "B": 7, "C": 6, "D": 5, "F": 0}  # MAKAUT letters
# name: (offset, multiplier) -> percentage = (gpa - offset) * multiplier
SCHEMES = {"makaut": (0.75, 10), "x10": (0, 10), "x9.5": (0, 9.5)}


def number(text, low=0, high=10):
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise ValueError(f"'{text}' is not a number.")
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{text} must be between {low} and {high}.")
    return value


def weighted(text):
    """SGPA, CGPA, YGPA: each line is 'credits value' (grade letter or 0-10)."""
    total = credits = 0
    for line in text.replace(",", " ").splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"Write each line as 'credits grade': {line}")
        c = number(parts[0], 0.5, 100)
        g = GRADES.get(parts[1].upper())
        total += c * (number(parts[1]) if g is None else g)
        credits += c
    if not credits:
        raise ValueError("Enter at least one line.")
    return total / credits


def ygpa(sgpa1, sgpa2, credits1=None, credits2=None):
    """Calculate a year's GPA from its two semester SGPAs.

    If semester credits are omitted, both semesters receive equal weight.
    """
    first, second = number(sgpa1), number(sgpa2)
    if (credits1 is None or str(credits1).strip() == "") and (credits2 is None or str(credits2).strip() == ""):
        w1 = w2 = 1
    elif not str(credits1 or "").strip() or not str(credits2 or "").strip():
        raise ValueError("Enter credits for both semesters, or leave both credit boxes empty.")
    else:
        w1, w2 = number(credits1, 0.5, 100), number(credits2, 0.5, 100)
    return (first * w1 + second * w2) / (w1 + w2)


def dgpa(text, course):
    """YGPAs in year order. Lateral entry starts from year 2."""
    weights = {"4": [1, 1, 1.5, 1.5], "lateral": [1, 1.5, 1.5], "3": [1, 1, 1]}[course]
    values = [number(v) for v in text.replace(",", " ").split()]
    if len(values) != len(weights):
        raise ValueError(f"Enter exactly {len(weights)} YGPA values.")
    return sum(v * w for v, w in zip(values, weights)) / sum(weights)


def scheme_values(scheme, offset, multiplier):
    if scheme in SCHEMES:
        return SCHEMES[scheme]
    return number(offset or 0, 0, 5), number(multiplier, 1, 25)


def to_percentage(gpa, offset, multiplier):
    return min(100, max(0, (number(gpa) - offset) * multiplier))


def to_gpa(percent, offset, multiplier):
    return min(10, number(percent, 0, 100) / multiplier + offset)


def marks_percentage(obtained, maximum):
    maximum = number(maximum, 1, 100000)
    return number(obtained, 0, maximum) / maximum * 100


def percentile_from_rank(rank, total):
    total = int(number(total, 1, 10**8))
    return (total - int(number(rank, 1, total))) / total * 100


def percentile_from_scores(mine, scores):
    values = [number(v, 0, 100000) for v in scores.replace(",", " ").split()]
    if not values:
        raise ValueError("Enter the class scores.")
    mine = number(mine, 0, 100000)
    return sum(v < mine for v in values) / len(values) * 100


WEIGHTS = {"4": [1, 1, 1.5, 1.5], "lateral": [1, 1.5, 1.5], "3": [1, 1, 1]}


def report(labels, sgpas, credits, course, weights):
    """Only SGPAs needed. Credits are optional: blank = equal weight."""
    rows, gap = [], False
    for lab, s, c in zip(labels, sgpas, credits):
        s, c = s.strip(), c.strip()
        if not s:
            if c:
                raise ValueError(f"Semester {lab}: credits given but SGPA is empty.")
            gap = True
            continue
        if gap:
            raise ValueError(f"Semester {lab} is filled but an earlier semester is empty.")
        rows.append((number(s), number(c, 0.5, 100) if c else None))
    if not rows:
        raise ValueError("Enter at least one SGPA.")
    if 0 < sum(c is not None for _, c in rows) < len(rows):
        raise ValueError("Enter credits for every semester, or leave all credit boxes empty.")
    w = [c or 1 for _, c in rows]
    cgpa = sum(s * x for (s, _), x in zip(rows, w)) / sum(w)
    first_year = 2 if course == "lateral" else 1
    years = []
    for i in range(0, len(rows) - 1, 2):
        pair = [(rows[i][0], w[i]), (rows[i + 1][0], w[i + 1])]
        years.append(sum(s * x for s, x in pair) / sum(x for _, x in pair))
    wt = weights
    dgpa = sum(y * k for y, k in zip(years, wt)) / sum(wt) if len(years) == len(wt) else None
    return {"semesters": len(rows), "sgpas": [s for s, _ in rows], "cgpa": cgpa, "years": [(first_year + i, y) for i, y in enumerate(years)],
            "dgpa": dgpa, "total_years": len(wt)}


def target_sgpa(cgpa, done, target, remaining):
    """Average SGPA needed over the remaining semesters (equal credits assumed)."""
    return (target * (done + remaining) - cgpa * done) / remaining
