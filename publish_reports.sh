#!/usr/bin/env bash
# Copies the step 5 reports and their assets to ../zfl-prototypes/fim-gesetze,
# then commits and pushes. Run from the repository root after step 5.
# Note: zfl-prototypes is published via public GitHub Pages.
set -euo pipefail

SRC="reports"
DEST="../zfl-prototypes/fim-gesetze"
FILES=(index.html unmatched_rechtsgrundlagen_report.html)

for f in "${FILES[@]}"; do
  [ -f "$SRC/$f" ] || { echo "Missing $SRC/$f, run step_5_generate_law_service_report.py first" >&2; exit 1; }
done
[ -d "$SRC/assets" ] || { echo "Missing $SRC/assets" >&2; exit 1; }
[ -d "../zfl-prototypes/.git" ] || { echo "../zfl-prototypes is not a git repository" >&2; exit 1; }

mkdir -p "$DEST"
for f in "${FILES[@]}"; do cp "$SRC/$f" "$DEST/$f"; done
rsync -a --delete "$SRC/assets/" "$DEST/assets/"

cd ../zfl-prototypes
git add fim-gesetze
if git diff --cached --quiet; then
  echo "No changes to publish."
  exit 0
fi

echo
echo "Changes to publish to zfl-prototypes/fim-gesetze:"
git diff --cached --stat
echo

if [ ! -t 0 ]; then
  echo "Not running interactively; refusing to publish without confirmation." >&2
  git reset -q -- fim-gesetze
  exit 1
fi

read -r -p "Commit and push these changes? [y/N] " reply
case "$reply" in
  y|Y|yes|YES) ;;
  *)
    echo "Aborted. Nothing committed or pushed."
    git reset -q -- fim-gesetze
    exit 0
    ;;
esac

git commit -m "feat: update fim-gesetze reports"
git push
echo "Published: https://digitalservicebund.github.io/zfl-prototypes/fim-gesetze/"
