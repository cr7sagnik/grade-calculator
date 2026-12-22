# Student Toolkit (Python + Flask)

- **Grades**: calculate SGPA from subject credits and grades, calculate YGPA from two semester SGPAs (optionally credit-weighted), and enter SGPAs for CGPA/DGPA; get CGPA, YGPA, DGPA, percentage, target planner, placement cut-off check, SGPA chart, print/PDF. University rules live in `universities.json`.
- **Notes**: handwritten photo to typed text (needs ANTHROPIC_API_KEY), typed text to a handwritten-style PNG.
- **Clock**: analog face with digital readout, world clock, alarm, stopwatch, timer.

## Run
    pip install -r requirements.txt
    python app.py        # http://127.0.0.1:5000
    pytest               # tests (pip install pytest)

Handwriting recognition: set ANTHROPIC_API_KEY (optionally CLAUDE_MODEL). Check recognised text for errors.
Grade rules differ by university and batch; verify against your regulations.
