import base64, json, os
from pathlib import Path
from flask import Flask, render_template, request
import calc

app = Flask(__name__)
UNIS = json.loads((Path(__file__).parent / "universities.json").read_text())
COURSES = {"4": ("4-year", range(1, 9)), "lateral": ("Lateral entry", range(3, 9)),
           "3": ("3-year", range(1, 7))}


def build(course, f):
    sems = list(COURSES[course][1])
    uni = f.get("uni", "makaut")
    if uni == "custom":
        scheme = (calc.number(f.get("offset") or 0, 0, 5), calc.number(f.get("multiplier") or 10, 1, 25))
    else:
        scheme = (UNIS[uni]["offset"], UNIS[uni]["multiplier"])
    weights = UNIS.get(uni, {}).get("weights", {}).get(course) or [1] * (len(sems) // 2)
    single = f.get("sgpa", "").strip()
    rows = [f.get(f"s{n}", "") for n in sems]
    credits = [f.get(f"c{n}", "") for n in sems]
    out = []
    if single:
        if any(v.strip() for v in rows + credits):
            raise ValueError("Use either the single SGPA box or the semester boxes, not both.")
        done = int(calc.number(f.get("done") or len(sems), 1, len(sems)))
        rows = [single] * done + [""] * (len(sems) - done)
        credits = [""] * len(sems)
        out.append(f"Assuming an SGPA of {calc.number(single):.2f} in each of {done} semester(s).")
    r = calc.report(sems, rows, credits, course, weights)
    out.append(f"CGPA after {r['semesters']} semester(s): {r['cgpa']:.2f}")
    out += [f"YGPA (Year {y}): {v:.2f}" for y, v in r["years"]]
    base = r["dgpa"] if r["dgpa"] is not None else r["cgpa"]
    pct = calc.to_percentage(base, *scheme)
    if r["dgpa"] is None:
        out += [f"DGPA: available once all {r['total_years']} years are complete",
                f"Percentage so far (from CGPA): {pct:.2f}%"]
    else:
        out += [f"DGPA: {r['dgpa']:.2f}", f"Final percentage (from DGPA): {pct:.2f}%"]
    out.append("Percentage by formula: " + " | ".join(
        f"{u['name']} {calc.to_percentage(base, u['offset'], u['multiplier']):.2f}%" for u in UNIS.values()))
    rank, total = f.get("rank", "").strip(), f.get("total", "").strip()
    if rank or total:
        if not (rank and total):
            raise ValueError("Enter both your rank and the class size.")
        out.append(f"Percentile (rank {rank} of {total}): {calc.percentile_from_rank(rank, total):.2f}")
    if f.get("scores", "").strip():
        out.append(f"Percentile among class scores: {calc.percentile_from_scores(r['cgpa'], f['scores']):.2f}")
    if f.get("target"):
        left = int(calc.number(f.get("remaining") or len(sems) - r["semesters"], 1, 8))
        need = calc.target_sgpa(r["cgpa"], r["semesters"], calc.number(f["target"]), left)
        out.append("Target: already guaranteed" if need <= 0 else
                   f"Target: not reachable (needs {need:.2f})" if need > 10 else
                   f"Target: you need an average SGPA of {need:.2f} over the next {left} semester(s)")
    if f.get("minpct"):
        m = calc.number(f["minpct"], 0, 100)
        out.append(f"Placement cut-off {m:g}%: {'meets it' if pct >= m else 'below it'} ({pct:.2f}%)")
    step = 260 / max(1, len(r["sgpas"]) - 1)
    dots = [(30 + i * step, 110 - s * 10, f"{s:.1f}", sems[i]) for i, s in enumerate(r["sgpas"])]
    return out, {"pts": " ".join(f"{x:.0f},{y:.0f}" for x, y, _, _ in dots), "dots": dots}


TABS = [("sgpa", "SGPA calculator"), ("ygpa", "YGPA calculator"), ("cgpa", "CGPA, DGPA & percentile"), ("convert", "Convert GPA / %")]
GRADE_OPTS = list(calc.GRADES.items())


def formula(u):
    if u["offset"]:
        return f"(GPA − {u['offset']:g}) × {u['multiplier']:g}"
    return f"GPA × {u['multiplier']:g}"


app.jinja_env.globals["formula"] = formula


def solve_sgpa(f):
    crs, grs = f.getlist("cr"), f.getlist("gr")
    if any(not c.strip() for c in crs):
        raise ValueError("Enter credits for every subject.")
    sgpa = calc.weighted("\n".join(f"{c} {g}" for c, g in zip(crs, grs)))
    pct = calc.to_percentage(sgpa, UNIS["makaut"]["offset"], UNIS["makaut"]["multiplier"])
    return [f"Your SGPA: {sgpa:.2f} / 10", f"Total credits: {sum(float(c) for c in crs):g}",
            f"Equivalent percentage (MAKAUT formula): {pct:.2f}%"]


def solve_ygpa(f):
    value = calc.ygpa(f.get("s1", ""), f.get("s2", ""),
                      f.get("c1", ""), f.get("c2", ""))
    credits = [f.get("c1", "").strip(), f.get("c2", "").strip()]
    if all(credits):
        total = sum(calc.number(c, 0.5, 100) for c in credits)
        return [f"Your YGPA: {value:.2f} / 10", f"Total semester credits: {total:g}",
                "Calculated using semester-credit weighting."]
    return [f"Your YGPA: {value:.2f} / 10", "Calculated with equal weight for both semesters."]


def solve_convert(f, mode, uni):
    if uni == "custom":
        off, mult = calc.number(f.get("offset") or 0, 0, 5), calc.number(f.get("multiplier") or 10, 1, 25)
    else:
        off, mult = UNIS[uni]["offset"], UNIS[uni]["multiplier"]
    if mode == "pct":
        return [f"GPA: {calc.to_gpa(f.get('value'), off, mult):.2f}"]
    return [f"Percentage: {calc.to_percentage(f.get('value'), off, mult):.2f}%"]


@app.route("/", methods=["GET", "POST"])
def grades():
    tab = request.args.get("tab", "sgpa")
    tab = tab if tab in dict(TABS) else "sgpa"
    course = request.args.get("course", "4")
    course = course if course in COURSES else "4"
    mode = "pct" if request.args.get("mode") == "pct" else "gpa"
    uni = request.args.get("uni", "makaut")
    uni = uni if uni in UNIS or uni == "custom" else "makaut"
    rows = [(f"Subject {i}", "4", "A") for i in (1, 2, 3)]
    lines = chart = error = None
    if request.method == "POST":
        if tab == "sgpa":
            rows = list(zip(request.form.getlist("sub"), request.form.getlist("cr"),
                            request.form.getlist("gr"))) or rows
        try:
            if tab == "sgpa":
                lines = solve_sgpa(request.form)
            elif tab == "ygpa":
                lines = solve_ygpa(request.form)
            elif tab == "convert":
                lines = solve_convert(request.form, mode, uni)
            else:
                lines, chart = build(course, request.form)
        except (ValueError, KeyError) as e:
            error = str(e)
    return render_template("grades.html", tabs=TABS, tab=tab, courses=COURSES, course=course, unis=UNIS,
                           uni=uni, mode=mode, rows=rows, grade_opts=GRADE_OPTS, lines=lines, chart=chart,
                           error=error, form=request.form,
                           rows_open=any(request.form.get(f"s{n}") for n in COURSES[course][1]))


@app.route("/notes")
def notes():
    return render_template("notes.html")


@app.route("/clock")
def clock():
    return render_template("clock.html")


@app.post("/api/ocr")
def ocr():
    f = request.files.get("image")
    if not f or f.mimetype not in ("image/jpeg", "image/png", "image/webp"):
        return {"error": "Upload a JPG, PNG or WebP image."}, 400
    data = f.read()
    if len(data) > 5_000_000:
        return {"error": "Image is too large (max 5 MB)."}, 413
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return {"error": "Set the ANTHROPIC_API_KEY environment variable to enable this."}, 503
    try:
        import anthropic
        msg = anthropic.Anthropic().messages.create(
            model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-6"), max_tokens=2000,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": f.mimetype,
                                             "data": base64.b64encode(data).decode()}},
                {"type": "text", "text": "Transcribe this handwritten note into clean typed text. "
                                         "Keep headings and lists. Return only the text."}]}])
        return {"text": msg.content[0].text}
    except Exception as e:
        return {"error": f"Recognition failed: {e}"}, 502


if __name__ == "__main__":
    app.run()
