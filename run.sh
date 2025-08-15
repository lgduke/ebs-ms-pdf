#!/usr/bin/env bash
set -euo pipefail

URL="${1:-https://home.ebs.co.kr/morning/board/6/502387/view/30000314417?hmpMnuId=101}"
OUT="${2:-Morning_Special_20250815.pdf}"
FONT_PATH="${3:-}"

if [[ -n "$FONT_PATH" ]]; then
  python fetch_to_pdf.py --url "$URL" --out "$OUT" --font "$FONT_PATH"
else
  python fetch_to_pdf.py --url "$URL" --out "$OUT"
fi
