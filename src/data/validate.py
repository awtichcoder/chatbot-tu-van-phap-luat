"""Kiểm tra văn bản trong kho luật có đúng là văn bản ghi ở tiêu đề/metadata hay không.

Bỏ khối metadata đầu file (trước dòng '---', có '**Số hiệu:**' sinh từ metadata nên không đáng tin),
rồi xét ~2.000 ký tự đầu của phần thân:
1. Số hiệu tự khai trong thân ("Luật số: ...", "Bộ luật số: ...", dòng "Số: ...") khác id -> mismatch.
2. Không có số hiệu tự khai: id hoặc tên luật (bỏ dấu câu) phải xuất hiện trong thân, không thì mismatch.
3. Thân văn bản trùng hệt văn bản khác (khác id) -> mismatch (duplicate_content).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata

import pandas as pd

# Chỉ nhận số hiệu "tự khai" ở đầu văn bản: "Luật số: ...", "Bộ luật số: ...", dòng "Số: ...".
# (Không nhận "theo Luật số 12/2017/QH14" — đó là văn bản được viện dẫn.)
RE_DECLARED = re.compile(
    r"(?:(?:Bộ\s+luật|Luật)\s+số\s*:|(?:^|\n)[ \t]*Số\s*:)\s*(\d{1,3}/\d{4}/[\wĐđ-]+)",
    re.IGNORECASE)
ABBR = {"hđnd": "hội đồng nhân dân", "ubnd": "ủy ban nhân dân", "hiv/aids": "hiv aids"}
TITLE_OVERLAP_MIN = 0.8


def _body(content: str, n: int | None = 2000) -> str:
    i = content.find("\n---\n")
    b = content[i + 5:] if 0 <= i < 1500 else content
    b = b.replace("\xa0", " ")
    return b if n is None else b[:n]


def _plain(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[^\w\s/]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _title_core(title: str) -> str:
    t = _plain(title.split("(")[0])
    t = " ".join(ABBR.get(w, w) for w in t.split())
    t = re.sub(r"\b(?:năm\s+)?(?:19|20)\d{2}\b", "", t).strip()
    stripped = re.sub(r"^(?:bộ luật|luật)\s*", "", t).strip()
    return stripped or t  # "Hiến pháp năm 2013" -> "hiến pháp"


def _title_in_body(core: str, body: str) -> bool:
    """Tên luật xuất hiện trong thân: khớp nguyên cụm, hoặc >= 80% từ của tên nằm trong 1 cửa sổ
    gần chỗ 'ban hành Luật ...' / dòng tiêu đề viết hoa."""
    pb = _plain(body)
    if not core:
        return False
    if core in pb:
        return True
    words = core.split()
    for m in re.finditer(r"ban hành (?:bộ )?luật (.{0,160})|\bluật\s+(.{0,160})", pb):
        window = set((m.group(1) or m.group(2) or "").split())
        if sum(w in window for w in words) / len(words) >= TITLE_OVERLAP_MIN:
            return True
    return False


def validate_laws(laws: pd.DataFrame, chars: int = 2000) -> pd.DataFrame:
    rows = []
    hashes = laws["content"].map(lambda c: hashlib.sha1(_plain(_body(c, None)).encode()).hexdigest())
    first_id_by_hash: dict[str, str] = {}
    for lid, h in zip(laws["id"], hashes):
        first_id_by_hash.setdefault(h, lid)
    dup_counts = hashes.value_counts()
    excl = laws["excluded"] if "excluded" in laws else pd.Series(False, index=laws.index)

    for r, h in zip(laws.itertuples(), hashes):
        body = _body(r.content, chars)
        declared = sorted({m.upper() for m in RE_DECLARED.findall(body)})
        id_in_body = r.id.upper() in body.upper()
        core = _title_core(r.title)
        title_in_body = _title_in_body(core, body)
        reasons = []
        # Số hiệu bị cụt đuôi (vd "75/2006/QH") vẫn coi là khớp.
        if declared and not any(r.id.upper().startswith(d) for d in declared):
            reasons.append(f"số hiệu trong thân: {', '.join(declared)}")
        if not declared and not id_in_body and not title_in_body:
            reasons.append("không thấy số hiệu hay tên luật trong thân")
        if dup_counts[h] > 1:
            same = (hashes == h) & (laws["id"] != r.id)
            others = laws.loc[same, "id"].tolist()
            # Chỉ là lỗi khi văn bản trùng kia đang được dùng (bản bị loại qua config không tính).
            active_others = laws.loc[same & ~excl, "id"].tolist()
            if active_others or getattr(r, "excluded", False):
                reasons.append(f"nội dung trùng với: {', '.join(others)}")
        # Tiêu đề thật của nội dung: câu 'Quốc hội ban hành Luật X.'
        # (gộp khoảng trắng trước: chữ hay bị ngắt dòng giữa từ, vd "Luật Dân qu\nân tự vệ")
        m = re.search(r"ban hành\s+((?:Bộ\s+)?[Ll]uật\s+[^.;]{2,80})", re.sub(r"\s+", " ", body))
        if m and not reasons:
            said = _title_core(m.group(1))
            t_ns, s_ns = core.replace(" ", ""), said.replace(" ", "")
            same_nospace = t_ns[:12] in s_ns or s_ns[:12] in t_ns
            tw, sw = core.split(), set(said.split())
            if tw and sw and not same_nospace and sum(w in sw for w in tw) / len(tw) < 0.5:
                reasons.append(f"tiêu đề khác tên luật trong thân ('{m.group(1).strip()}')")
        rows.append({
            "id": r.id, "title": r.title, "declared_numbers": ", ".join(declared),
            "id_in_body": id_in_body, "title_in_body": title_in_body,
            "body_says": m.group(1).strip() if m else "",
            "status": "mismatch" if reasons else "ok", "reason": "; ".join(reasons),
        })
    return pd.DataFrame(rows)


def duplicate_groups(laws: pd.DataFrame) -> list[list[str]]:
    """Các nhóm văn bản (đang dùng) có thân văn bản trùng hệt nhau."""
    h = laws["content"].map(lambda c: hashlib.sha1(_plain(_body(c, None)).encode()).hexdigest())
    groups = laws.groupby(h)["id"].apply(list)
    return [g for g in groups if len(g) > 1]


def count_declaring(laws: pd.DataFrame, number: str) -> int:
    """Số văn bản có số hiệu tự khai (Luật số: ...) bằng `number` ở đầu thân."""
    return int(sum(number.upper() in {m.upper() for m in RE_DECLARED.findall(_body(c))}
                   for c in laws["content"]))
