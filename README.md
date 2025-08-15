# EBS 모닝스페셜 방송내용 → PDF 자동 저장기

EBS 게시판의 '모닝스페셜' 방송내용 페이지(1부–2부)를 자동으로 가져와 **한글 폰트 적용 PDF**로 저장합니다.

## 설치

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 사용법

```bash
python fetch_to_pdf.py --url "https://home.ebs.co.kr/morning/board/6/502387/view/30000314417?hmpMnuId=101" --out "Morning_Special_20250815.pdf"
```

### 폰트 이슈(한글 깨짐 방지)
- 가능하면 시스템에 설치된 한글 TTF 경로를 지정하세요:
  ```bash
  python fetch_to_pdf.py --url "<URL>" --out "Morning_Special_20250815.pdf" --font "/Library/Fonts/NanumGothic.ttf"
  ```
- 폰트 경로를 지정하지 않으면 다음 순서를 시도합니다:
  1) NanumGothic / NotoSansCJKkr / AppleSDGothicNeo 경로 자동 탐색
  2) ReportLab 내장 CID 폰트 `HYSMyeongJo-Medium` (일부 환경에서 잘 표시됨)
  3) 최후에는 Helvetica (한글은 네모로 나올 수 있음)

## 참고
- 페이지 구조가 달라지면 선택자(`div.view_cont` 등)를 바꿔야 할 수 있습니다.
- 기본적으로 본문 텍스트 중 `1부`부터 시작하여 `첨부파일`/`댓글` 등의 섹션 앞에서 잘라내어 저장합니다.
