"""Copy the study's results into results/ with every participant name replaced
by their participant code.

    .venv/Scripts/python stats/publish.py

The consent form promises that only participant codes appear in anything
published. stats/out/, findings/ and study/sittings.csv all carry first names,
because that is how the launcher and the exporter key people; they stay local
(see .gitignore). This script is the only route from them into the repository:
it rewrites names and folder slugs to codes using the registry in
analysis/_index/participants.csv, then refuses to finish if any name survives.

Run it after the rest of the pipeline (analyze, composite, models, polar,
hit_placement, rank_analysis, deck_models, build_report).
"""
import csv
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(ROOT, "analysis", "_index", "participants.csv")
DEST = os.path.join(ROOT, "results")

# source -> published name (relative to results/)
SOURCES = {
    os.path.join("findings", "analysis-summary.md"): "findings.md",
    os.path.join("study", "sittings.csv"): "sittings.csv",
    os.path.join("study", "valorant_ranks.csv"): "valorant_ranks.csv",
}
OUT_DIR = os.path.join(ROOT, "stats", "out")
B = r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])"   # a whole name, with _ as a boundary
TEXT_EXT = {".csv", ".json", ".html", ".md", ".txt"}

# The analysis summary links to a private report page; point at the copy here.
EXTRA = [(re.compile(r"Interactive report page: https://claude\.ai/artifact/\S+"),
          "Interactive report page: [report.html](report.html)")]


def load_registry():
    with open(REGISTRY, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("participant")]
    if not rows:
        sys.exit("No participants in %s" % REGISTRY)
    return rows


def make_rewriter(rows):
    subs = []
    # Underscore counts as a separator: run ids look like flicks_Alice_2026_...
    # Longest first so no name is clobbered by a shorter one inside it.
    for r in sorted(rows, key=lambda r: -len(r["name"])):
        code = r["participant"]
        subs.append((re.compile(B % re.escape(r["name"])), code))
        if r["slug"]:
            # Folder names and run ids: analysis/gridshot/alice/, alice_2026-09-10_...
            subs.append((re.compile(B % re.escape(r["slug"])), code.lower()))

    def rewrite(text):
        for pat, rep in EXTRA + subs:
            text = pat.sub(rep, text)
        return text
    return rewrite


def leftovers(text, rows):
    hits = set()
    for r in rows:
        for word in {r["name"], r["slug"]} - {""}:
            if re.search(B % re.escape(word), text, re.IGNORECASE):
                hits.add(r["name"])
    return hits


def main():
    rows = load_registry()
    rewrite = make_rewriter(rows)

    jobs = [(os.path.join(ROOT, src), dst) for src, dst in SOURCES.items()]
    for name in sorted(os.listdir(OUT_DIR)):
        if os.path.splitext(name)[1].lower() in TEXT_EXT:
            jobs.append((os.path.join(OUT_DIR, name), os.path.join("stats", name)))

    if os.path.isdir(DEST):
        shutil.rmtree(DEST)
    problems = {}
    for src, dst in jobs:
        if not os.path.exists(src):
            print("  skip (missing): %s" % os.path.relpath(src, ROOT))
            continue
        with open(src, encoding="utf-8", newline="") as f:
            text = rewrite(f.read())
        bad = leftovers(text, rows)
        if bad:
            problems[dst] = bad
        out = os.path.join(DEST, dst)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print("  %s" % dst)

    if problems:
        shutil.rmtree(DEST)
        for dst, names in problems.items():
            print("NAME LEFT IN %s: %s" % (dst, ", ".join(sorted(names))))
        sys.exit("Refusing to publish; results/ removed.")
    print("Wrote %d files to results/, %d participants pseudonymised."
          % (len(jobs), len(rows)))


if __name__ == "__main__":
    main()
