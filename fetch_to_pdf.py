#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EBS '모닝스페셜' 방송 내용(1부–2부) 자동 수집 → PDF 저장 스크립트
- URL 예: https://home.ebs.co.kr/morning/board/6/502387/view/30000314417?hmpMnuId=101

사용법:
  python fetch_to_pdf.py --url "<EBS_페이지_URL>" --out "Morning_Special_20250815.pdf"

필요 라이브러리: requests, beautifulsoup4, lxml, reportlab, charset-normalizer
"""

import re
import sys
import argparse
import unicodedata
import requests
from bs4 import BeautifulSoup
from charset_normalizer import from_bytes
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36"
}

def smart_decode(content: bytes) -> str:
    """
    Try to decode HTML bytes robustly, preferring declared encoding, falling back to detection.
    """
    # Try detecting with charset-normalizer
    detection = from_bytes(content).best()
    if detection and detection.encoding:
        try:
            return content.decode(detection.encoding, errors="replace")
        except Exception:
            pass
    # Fallbacks
    for enc in ("utf-8", "euc-kr", "cp949", "iso-8859-1"):
        try:
            return content.decode(enc, errors="replace")
        except Exception:
            continue
    # Last resort
    return content.decode("utf-8", errors="replace")

def fetch_html(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=20)
    # Respect server-declared encoding if present
    if r.encoding:
        try:
            r.encoding = r.encoding  # keep server choice
            return r.text
        except Exception:
            pass
    # Otherwise use robust decoding
    return smart_decode(r.content)

def clean_text(s: str) -> str:
    # Normalize and strip excessive whitespace
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r'\r\n?', '\n', s)
    s = re.sub(r'[ \t]+', ' ', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()

def extract_main_content(html: str):
    """
    Heuristically extract title, date (if present), and the post body (1부~2부 포함).
    EBS 게시판 공통 구조를 우선 시도하고, 안 맞으면 백업 선택자들을 순회.
    """
    soup = BeautifulSoup(html, "lxml")

    # Remove scripts/styles
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    # Title candidates
    title = None
    for sel in [
        ".view_head .tit", ".board_view .tit", "h3.tit", "div.tit", "h2", "h1"
    ]:
        el = soup.select_one(sel)
        if el and el.get_text(strip=True):
            title = el.get_text(strip=True)
            break

    # Date candidates
    date_text = None
    for sel in [
        ".view_head .date", ".board_view .date", ".info .date", ".write .date", ".view_head .etc li"
    ]:
        el = soup.select_one(sel)
        if el and el.get_text(strip=True):
            date_text = el.get_text(" ", strip=True)
            break

    # Body candidates typical for EBS board (try most specific first)
    body = None
    for sel in [
        "div.view_cont", "div.view_cnt", "div.board_view .cont", "div.board_view", "div#view", "article", "div#content", "div#contents"
    ]:
        el = soup.select_one(sel)
        if el and el.get_text(strip=True):
            body = el
            break

    # If none matched, fallback to the largest text block under main content region
    if body is None:
        candidates = sorted(
            soup.find_all(lambda t: t.name in ("div","section","article") and t.get_text(strip=True)),
            key=lambda t: len(t.get_text()), reverse=True
        )
        body = candidates[0] if candidates else soup.body

    # Extract plain text with line breaks
    # Also preserve simple headings and list markers as text
    # Convert <br> to \n
    for br in body.find_all("br"):
        br.replace_with("\n")

    # Insert newlines before block-level tags to avoid run-on
    for blk in body.find_all(['p','li','h1','h2','h3','h4','h5','h6']):
        if blk.string is None:
            continue
        # no-op; just rely on get_text with separator

    text = body.get_text("\n", strip=True)
    text = clean_text(text)

    # Try to slice the "방송 내용" only if it is mixed with other sections
    # Keep from "1부" until end when present
    anchors = [m.start() for m in re.finditer(r"\b1부\b", text)]
    if anchors:
        text = text[anchors[0]:].strip()

    # Optionally stop after "2부" ends if there are trailing unrelated segments like 댓글
    # Heuristic: Cut off on patterns like '첨부파일', '댓글', '의견쓰기'
    cut_patterns = [r"\b첨부파일\b", r"\b댓글\b", r"\b의견쓰기\b", r"\b이전글\b", r"\b다음글\b"]
    for pat in cut_patterns:
        m = re.search(pat, text)
        if m and m.start() > 50:
            text = text[:m.start()].rstrip()
            break

    return title, date_text, text

def register_korean_font(preferred_ttf: str = None):
    """
    Register a Korean-capable font for ReportLab.
    Priority:
      1) User-provided TTF (e.g., /System/Library/Fonts/AppleSDGothicNeo.ttf or NanumGothic.ttf)
      2) NanumGothic (common install paths)
      3) NotoSansCJKkr (common install paths)
      4) Built-in CID font 'HYSMyeongJo-Medium' (works if viewer has Korean CID fonts)
    Returns the font name to use.
    """
    # 1) User-provided path
    if preferred_ttf:
        try:
            pdfmetrics.registerFont(TTFont("KRFont", preferred_ttf))
            return "KRFont"
        except Exception:
            pass

    # 2) NanumGothic common paths
    for path in [
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/Library/Fonts/NanumGothic.ttf",
        os.path.expanduser("~/Library/Fonts/NanumGothic.ttf"),
    ]:
        try:
            pdfmetrics.registerFont(TTFont("KRFont", path))
            return "KRFont"
        except Exception:
            continue

    # 3) NotoSansCJKkr common paths
    for path in [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/AppleSDGothicNeo.ttf",
        "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
    ]:
        try:
            pdfmetrics.registerFont(TTFont("KRFont", path))
            return "KRFont"
        except Exception:
            continue

    # 4) CID fallback
    try:
        pdfmetrics.registerFont(UnicodeCIDFont("HYSMyeongJo-Medium"))
        return "HYSMyeongJo-Medium"
    except Exception:
        # As absolute last fallback, try Helvetica (may show tofu for Hangul)
        return "Helvetica"

def make_pdf(output_path: str, title: str, date_text: str, body_text: str, font_name: str):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=18*mm, leftMargin=18*mm,
        topMargin=18*mm, bottomMargin=18*mm
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='KRTitle', alignment=TA_CENTER, fontName=font_name, fontSize=16, spaceAfter=12, leading=20))
    styles.add(ParagraphStyle(name='KRMeta', alignment=TA_CENTER, fontName=font_name, fontSize=10, spaceAfter=14, leading=14))
    styles.add(ParagraphStyle(name='KRBody', alignment=TA_LEFT, fontName=font_name, fontSize=11, leading=16))

    story = []
    if title:
        story.append(Paragraph(title, styles['KRTitle']))
    else:
        story.append(Paragraph("EBS 모닝스페셜 방송 내용", styles['KRTitle']))
    if date_text:
        story.append(Paragraph(date_text, styles['KRMeta']))

    # Convert body newlines to <br/> for Paragraph
    safe_html = body_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    safe_html = safe_html.replace("\n", "<br/>")
    story.append(Paragraph(safe_html, styles['KRBody']))

    doc.build(story)

def main():
    ap = argparse.ArgumentParser(description="EBS 모닝스페셜 방송내용(1부–2부) → PDF 저장기")
    ap.add_argument("--url", required=True, help="EBS 방송내용 페이지 URL")
    ap.add_argument("--out", required=True, help="저장할 PDF 파일명 (예: Morning_Special_20250815.pdf)")
    ap.add_argument("--font", default=None, help="선택: 한글 TTF 폰트 경로 (예: /Library/Fonts/NanumGothic.ttf)")
    args = ap.parse_args()

    html = fetch_html(args.url)
    title, date_text, body_text = extract_main_content(html)

    if not body_text:
        print("본문을 찾지 못했습니다. 선택자를 조정해 주세요.", file=sys.stderr)
        sys.exit(2)

    font_name = register_korean_font(args.font)
    make_pdf(args.out, title, date_text, body_text, font_name)
    print(f"[OK] PDF 저장 완료: {args.out}  (폰트: {font_name})")

if __name__ == "__main__":
    main()
