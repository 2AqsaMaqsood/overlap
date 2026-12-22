# Overlap: plagiarism detector

Compares a class set of `.txt` submissions with each other using 3-word shingles and
Jaccard similarity, ranks every pair and highlights the shared passages.

## Run it

You only need **Python 3.8 or newer** (python.org). No `pip install`, no internet.
On Windows, tick **Add Python to PATH** while installing.

1. Unzip the folder.
2. Start the app:
   - **Windows:** double-click `run.bat`
   - **macOS / Linux:** open a terminal in the folder and run `python3 run.py`
3. Your browser opens at `http://127.0.0.1:8000` (the terminal shows the exact address).
4. Click **Try a sample class**, or add your own files.
5. Stop with `Ctrl+C` in the terminal, or close the window.

Command line only:

    python cli.py samples --template samples/assignment/question.txt --csv report.csv

Run the tests:

    python -m unittest

(On macOS / Linux type `python3` instead of `python`.)

## How it works

1. **Clean:** lower-case, drop punctuation and invisible characters.
2. **Shingle:** every run of 3 consecutive words.
   "the cat sat on the mat" gives {the cat sat, cat sat on, sat on the, on the mat}.
3. **Ignore the question:** shingles from the assignment text are removed.
4. **Score:** Jaccard = shared shingles / all different shingles.
5. **Rank and flag:** pairs above the threshold (default 30%) need review.

Worked example: A = "the cat sat on the mat", B = "the cat sat on the sofa".
Each has 4 shingles, 3 are shared, 5 are different in total, so Jaccard = 3/5 = 60%.

**Containment** (shared / shingles of the shorter text) is shown too. One copied paragraph
can give a low Jaccard score, so pairs whose containment is above the threshold are
marked "Shared passage".

## Project layout

| Path | Purpose |
|---|---|
| `detector/engine.py` | cleaning, shingling, similarity, passage matching |
| `detector/files.py` | reading files, CSV report |
| `server.py`, `run.py` | local web server and launcher |
| `cli.py` | command line version |
| `web/` | the interface (plain HTML, CSS, JavaScript) |
| `samples/` | six invented demo essays and the assignment question |
| `tests/` | unit and server tests |

## Limits

- Finds shared **wording**, not copied ideas. Heavy paraphrasing or translation slips through.
- Compares submissions with each other only, not with the web.
- Does not catch look-alike letters from other alphabets.
- `.txt` only; up to 150 files per check.
- A high score is a reason to read the pair, not proof of cheating.

## Troubleshooting

- **"Python was not found":** install it from python.org with "Add Python to PATH" ticked.
- **Page does not open:** copy the address from the terminal into your browser.
- **Do not double-click `web/index.html`:** the page needs `run.py` to be running.
