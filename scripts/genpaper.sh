#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
HDSS_DIR="$( dirname "$SCRIPT_DIR" )"
PAPER_DIR="$HDSS_DIR/paper"

rm -f "$HDSS_DIR/paper.md" "$HDSS_DIR/paper.html" "$HDSS_DIR/paper.pdf"

# 1. Concatenate shards into monolith paper.md
if [ -f "$PAPER_DIR/header.md" ]; then
  cat "$PAPER_DIR/header.md" > "$HDSS_DIR/paper.md"
  printf "\n\n" >> "$HDSS_DIR/paper.md"
fi

find "$PAPER_DIR" -maxdepth 1 -type f -name "*.md" ! -name "header.md" ! -name "footer.md" -print0 \
  | sort -z -V \
  | while IFS= read -r -d '' file; do
      echo "Adding section: $(basename "$file")"
      cat "$file" >> "$HDSS_DIR/paper.md"
      printf "\n\n" >> "$HDSS_DIR/paper.md"
    done

if [ -f "$PAPER_DIR/footer.md" ]; then
  cat "$PAPER_DIR/footer.md" >> "$HDSS_DIR/paper.md"
fi

# 2. Write print/screen stylesheet
cat > "$HDSS_DIR/custom.css" << 'EOF'
body {
  font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
  line-height: 1.6;
  max-width: 900px;
  margin: 0 auto;
  padding: 1.5em 2em;
  color: #1e293b;
}
h1, h2, h3, h4 {
  margin-top: 1.5em;
  margin-bottom: 0.5em;
  color: #0f172a;
}
a { color: #2563eb; text-decoration: none; }
a:hover { text-decoration: underline; }
img { max-width: 100%; height: auto; display: block; margin: 1em auto; }
table { border-collapse: collapse; width: 100%; margin: 1em 0; font-size: 0.92em; }
th, td { padding: 0.5em 0.65em; border: 1px solid #cbd5e1; }
th { background: #f1f5f9; }
pre, code { background: #f1f5f9; border-radius: 4px; font-size: 0.9em; }
code { padding: 0.12em 0.35em; }
pre { padding: 1em; overflow-x: auto; }
pre code { padding: 0; background: transparent; }
blockquote { border-left: 4px solid #cbd5e1; margin-left: 0; padding-left: 1em; color: #475569; }
.title { text-align: center; }
.katex-display { margin: 1em 0; overflow-x: auto; }
EOF

# 3. Rewrite shard-relative image paths so monolith paper.md, paper.html, and paper.pdf all resolve paper/img/
sed -i 's|](img/|](paper/img/|g' "$HDSS_DIR/paper.md"

cd "$HDSS_DIR"
pandoc paper.md -o paper.html \
  --standalone \
  --katex \
  --metadata title="High-Density Semantic Scripting (HDSS): Isolated Multi-Subset Specification, Agnostic Packaging, and Empirical Evaluation" \
  --css=custom.css

# Prefer vendored KaTeX for offline/deterministic HTML and PDF rendering.
if [ -f "$HDSS_DIR/vendor/katex/katex.min.js" ]; then
  sed -i 's|https://cdn.jsdelivr.net/npm/katex@latest/dist/|vendor/katex/|g' "$HDSS_DIR/paper.html"
  sed -i 's| defer=""||g' "$HDSS_DIR/paper.html"
fi

# 4. Print PDF via headless Chrome (renders KaTeX & SVG crisply)
CHROME_BIN=""
for candidate in google-chrome-stable google-chrome chromium chromium-browser; do
  if command -v "$candidate" &> /dev/null; then
    CHROME_BIN="$candidate"
    break
  fi
done

if [ -n "$CHROME_BIN" ]; then
  "$CHROME_BIN" \
    --headless=new \
    --disable-gpu \
    --no-sandbox \
    --disable-dev-shm-usage \
    --run-all-compositor-stages-before-draw \
    --virtual-time-budget=15000 \
    --print-to-pdf="$HDSS_DIR/paper.pdf" \
    "file://${HDSS_DIR}/paper.html" \
    >/dev/null 2>&1
fi

echo "Built:"
ls -lh "$HDSS_DIR/paper.md" "$HDSS_DIR/paper.html" "$HDSS_DIR/paper.pdf"
