#!/bin/bash
# Build report/main.pdf. Run from the project folder:  bash report/build.sh
# Before a final build, refresh the generated results:
#   python analysis/klm.py --json analysis/output/klm.json
#   python analysis/klm_figure.py
#   python analysis/analyze.py            (only once results/ holds participant files)
#   python analysis/report_results.py
set -e
cd "$(dirname "$0")"
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
bibtex main >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex | grep -E "Warning|Overfull" | grep -v "Font shape" || true
rm -f main.aux main.bbl main.blg main.log main.out
echo "built report/main.pdf"
