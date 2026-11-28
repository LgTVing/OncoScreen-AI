#!/usr/bin/env python3
"""Khai phá từ điển ung bướu tiếng Việt từ tập ViMedNer (~7.622 câu, GitHub tdtrinh11/ViMedNer).

Mục đích:
- Tải (hoặc đọc từ cache local) 3 tập train/dev/test của ViMedNer mà KHÔNG commit dữ liệu thô 3 MB vào Git.
- Lọc đúng các câu liên quan ung bướu / tầm soát và trích xuất thực thể theo 5 nhãn chuẩn:
  `trieu_chung_benh`, `bien_phap_chan_doan`, `bien_phap_dieu_tri`, `ten_benh`, `nguyen_nhan_benh`.
- Xuất từ điển rút gọn `vinh-data/lexicons/vimedner_oncology_lexicon.json` phục vụ:
  (1) Mở rộng từ điển red-flag (`red_flags_enriched.json`) và `intake.py`.
  (2) Mở rộng danh sách thuật ngữ chẩn đoán/điều trị cần chặn S1 trong `patches/ai_core_recommended_patches.md`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT_PATH = REPO_ROOT / "vinh-data" / "lexicons" / "vimedner_oncology_lexicon.json"
RAW_BASE_URL = "https://raw.githubusercontent.com/tdtrinh11/ViMedNer/master/data"

ONCO_FILTER_RE = re.compile(
    r"ung thư|khối u|u ác|ác tính|di căn|sinh thiết|hóa trị|xạ trị|polyp|tầm soát|nhũ ảnh|nội soi|"
    r"xơ gan|viêm gan|hpv|psa|afp|u vú|u phổi|u gan|u đại tràng|u dạ dày|u cổ tử cung|bạch cầu|"
    r"u lympho|melanoma|carcinoma|khàn tiếng|nuốt nghẹn|phân đen|ho ra máu",
    re.IGNORECASE,
)

ENTITY_TYPES = (
    "ten_benh",
    "trieu_chung_benh",
    "bien_phap_chan_doan",
    "bien_phap_dieu_tri",
    "nguyen_nhan_benh",
)


def load_split_text(split_name: str, cache_dir: Path | None) -> str:
    if cache_dir is not None:
        local_file = cache_dir / f"{split_name}.txt"
        if local_file.exists():
            return local_file.read_text(encoding="utf-8")
    url = f"{RAW_BASE_URL}/{split_name}.txt"
    req = urllib.request.Request(url, headers={"User-Agent": "OncoScreen-Data-Curator/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_bio_sentences(text: str) -> list[tuple[list[str], list[str]]]:
    sentences: list[tuple[list[str], list[str]]] = []
    toks: list[str] = []
    tags: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            if toks:
                sentences.append((toks, tags))
                toks, tags = [], []
            continue
        parts = line.split()
        if len(parts) >= 2:
            toks.append(parts[0])
            tags.append(parts[-1])
    if toks:
        sentences.append((toks, tags))
    return sentences


def normalize_entity(tokens: list[str]) -> str:
    text = " ".join(tokens).replace("_", " ")
    text = re.sub(r"\s*([-/.,])\s*", r"\1", text)
    return text.strip(" ,.;:()\"'").lower()


def mine(cache_dir: Path | None = None, top_k: int = 80) -> dict:
    all_sentences: list[tuple[list[str], list[str]]] = []
    for split in ("train", "dev", "test"):
        all_sentences.extend(parse_bio_sentences(load_split_text(split, cache_dir)))

    counters = {etype: Counter() for etype in ENTITY_TYPES}
    onco_count = 0

    for toks, tags in all_sentences:
        sentence_str = " ".join(toks).replace("_", " ")
        if not ONCO_FILTER_RE.search(sentence_str):
            continue
        onco_count += 1
        idx = 0
        while idx < len(toks):
            tag = tags[idx]
            if tag.startswith("B-"):
                etype = tag[2:]
                span = [toks[idx]]
                j = idx + 1
                while j < len(toks) and tags[j] == f"I-{etype}":
                    span.append(toks[j])
                    j += 1
                ent = normalize_entity(span)
                if etype in counters and 2 <= len(ent) <= 60:
                    counters[etype][ent] += 1
                idx = j
            else:
                idx += 1

    return {
        "source": "tdtrinh11/ViMedNer (GitHub)",
        "url": "https://github.com/tdtrinh11/ViMedNer",
        "total_sentences_scanned": len(all_sentences),
        "oncology_sentences_matched": onco_count,
        "usage_policy": (
            "Chỉ dùng làm từ điển hỗ trợ mở rộng red_flags.json, intake.py và từ khóa chặn S1 trong safety.py; "
            "KHÔNG nạp vào RAG."
        ),
        "entities": {
            etype: [{"term": term, "freq": freq} for term, freq in counters[etype].most_common(top_k)]
            for etype in ENTITY_TYPES
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Khai phá từ điển ung bướu từ ViMedNer.")
    parser.add_argument("--cache-dir", type=Path, default=None, help="Thư mục chứa train/dev/test.txt nếu đã tải sẵn")
    parser.add_argument("--top-k", type=int, default=80, help="Số thực thể phổ biến nhất mỗi nhãn")
    args = parser.parse_args()

    result = mine(cache_dir=args.cache_dir, top_k=args.top_k)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[OK] Đã quét {result['total_sentences_scanned']} câu ViMedNer -> "
        f"{result['oncology_sentences_matched']} câu ung bướu -> lưu {OUT_PATH}"
    )
    for etype, items in result["entities"].items():
        print(f"  - {etype}: {len(items)} terms (top 5: {[x['term'] for x in items[:5]]})")


if __name__ == "__main__":
    main()
