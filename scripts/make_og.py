#!/usr/bin/env python3
"""OG 공유 카드(1200×630) 생성 — 배포물에 포함할 정적 이미지.

소셜·메신저 공유 카드는 이미지가 없으면 빈 카드가 된다. 페이지 수치를
손으로 그리지 않는다는 원칙과 충돌하지 않도록, 카드에는 **구조**만 담고
수치는 페이지가 그린다(카드에도 stats.json 요약을 넣고 싶으면 --stats 로 넘긴다).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1200, 630
PAPER = (244, 241, 234)
INK = (20, 23, 26)
SOFT = (74, 85, 96)
TEAL = (15, 94, 87)
OCHRE = (138, 79, 11)
RULE = (214, 207, 192)

FONT_CANDIDATES = [
    ROOT / ".fonts/NotoSansKR-700.ttf",
    Path("/workspace/.fonts/NotoSansKR-700.ttf"),
    Path("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"),
]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs/og.png"))
    ap.add_argument("--stats", default=str(ROOT / "results/final/stats.json"))
    args = ap.parse_args(argv)

    stats = {}
    p = Path(args.stats)
    if p.exists():
        stats = json.loads(p.read_text(encoding="utf-8"))

    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 격자
    for x in range(0, W, 40):
        d.line([(x, 0), (x, H)], fill=(236, 232, 223))
    for y in range(0, H, 40):
        d.line([(0, y), (W, y)], fill=(236, 232, 223))

    # 좌측 악센트 바
    d.rectangle([0, 0, 14, H], fill=TEAL)

    d.text((72, 74), "NARA DISCOVERY · REPRODUCIBILITY", font=font(22, True), fill=SOFT)
    d.text((72, 118), "숫자를 손으로 쓰지 않는 논문", font=font(62, True), fill=INK)
    d.text((72, 200), "수집·정제·판정·평가의 모든 지표를 한 명령으로 재생성", font=font(26), fill=SOFT)
    d.text((72, 240), "stats.json → 원고 · 대시보드. 다르면 verify 가 실패합니다.", font=font(26), fill=SOFT)

    # 방법별 nDCG 막대 (stats 에서만)
    methods = [
        ("어휘 TF-IDF", stats.get("lexical_ndcg_at_k")),
        ("임베딩", stats.get("embedding_ndcg_at_k")),
        ("RRF 융합", stats.get("rrf_ndcg_at_k")),
    ]
    x0, y0 = 72, 330
    d.line([(x0, y0 - 14), (W - 72, y0 - 14)], fill=RULE, width=2)
    d.text((x0, y0 - 46), "nDCG @ %s" % stats.get("eval_primary_k", "k"),
           font=font(20, True), fill=SOFT)
    for i, (label, value) in enumerate(methods):
        y = y0 + i * 62
        d.text((x0, y + 8), label, font=font(22), fill=INK)
        bx = x0 + 220
        bw = int(560 * (value or 0))
        d.rectangle([bx, y + 2, bx + bw, y + 34], fill=TEAL if i < 2 else OCHRE)
        d.rectangle([bx, y + 2, bx + 560, y + 34], outline=RULE, width=1)
        d.text((bx + 580, y + 6), "%.3f" % (value or 0), font=font(22, True), fill=INK)

    # 하단
    d.line([(72, 540), (W - 72, 540)], fill=RULE, width=2)
    d.text((72, 556), "GitHub · nara-discovery-repro", font=font(20), fill=SOFT)
    d.text((W - 372, 556), "송창기 · 국가기록원 기록관리교육센터", font=font(20), fill=SOFT)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)
    print(f"[og] {out} ({out.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
