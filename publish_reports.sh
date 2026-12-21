#!/usr/bin/env bash
# Copies the step 5 reports and their assets to ../zfl-prototypes/fim-gesetze,
# then commits and pushes. Run from the repository root after step 5.
# Note: zfl-prototypes is published via public GitHub Pages.
set -euo pipefail

SRC="reports"
DEST="../zfl-prototypes/fim-gesetze"
FILES=(law_service_report.html unmatched_rechtsgrundlagen_report.html)

for f in "${FILES[@]}"; do
  [ -f "$SRC/$f" ] || { echo "Missing $SRC/$f, run step_5_generate_law_service_report.py first" >&2; exit 1; }
done
[ -d "$SRC/assets" ] || { echo "Missing $SRC/assets" >&2; exit 1; }
[ -d "../zfl-prototypes/.git" ] || { echo "../zfl-prototypes is not a git repository" >&2; exit 1; }

mkdir -p "$DEST"
for f in "${FILES[@]}"; do cp "$SRC/$f" "$DEST/$f"; done
rsync -a --delete "$SRC/assets/" "$DEST/assets/"
# Folder URL serves the main report
cp "$SRC/law_service_report.html" "$DEST/index.html"

cd ../zfl-prototypes
git add fim-gesetze
if git diff --cached --quiet; then
  echo "No changes to publish."
  exit 0
fi
git commit -m "feat: update fim-gesetze reports"
git push
echo "Published: https://digitalservicebund.github.io/zfl-prototypes/fim-gesetze/"
