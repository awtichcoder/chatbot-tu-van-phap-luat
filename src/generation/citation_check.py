"""Kiểm tra trích dẫn trong câu trả lời có nằm trong các điều luật đã đưa vào <ngu_canh> không.

Định dạng trích dẫn theo prompts/answer.txt: [Điều X, Khoản Y, Tên văn bản].
Chấp nhận thêm các biến thể hay gặp: thiếu Khoản ([Điều X, Tên văn bản]), có Điểm
([Điều X, Khoản Y, Điểm a, Tên văn bản]), nhiều trích dẫn trong một cặp ngoặc ngăn bởi ";".

Một trích dẫn hợp lệ khi:
1. Tên văn bản khớp với một văn bản trong ngữ cảnh (so lõi tên sau chuẩn hoá: bỏ "Luật/Bộ luật",
   năm, dấu câu, mở rộng viết tắt trong config data.name_aliases; hoặc ghi đúng số hiệu law_id).
2. Nếu ghi năm, năm phải trùng năm của văn bản đó (khi biết năm).
3. Điều X có trong ngữ cảnh của văn bản đó.
4. Nếu ghi Khoản Y, khoản đó có trong ngữ cảnh của điều đó.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from src.data.citations import norm_law_name, norm_text

__all__ = ["Citation", "extract_citations", "match_citations", "check_citations"]

RE_BRACKET = re.compile(r"\[([^\[\]]+)\]")
RE_CITE = re.compile(
    r"^\s*Điều\s+(?P<article>\d+[a-zđ]?)\s*"
    r"(?:,\s*Khoản\s+(?P<clause>\d+)\s*)?"
    r"(?:,\s*Điểm\s+(?P<point>[a-zđ])\s*)?"
    r",\s*(?P<law>.+?)\s*$",
    re.IGNORECASE,
)
# Năm đứng riêng ("Bộ luật Lao động 2019"), không lấy năm nằm trong số hiệu ("100/2015/QH13"):
# luật sửa đổi hay ghi số hiệu của luật được sửa trong tên, năm đó không phải năm ban hành.
RE_YEAR = re.compile(r"(?<![/\d])((?:19|20)\d{2})(?![/\d])")


@dataclass
class Citation:
    raw: str
    article_no: str
    clause_no: int | None
    point: str | None
    law_name: str
    year: int | None


def extract_citations(answer: str) -> list[Citation]:
    """Lấy mọi trích dẫn dạng [Điều X, (Khoản Y,) (Điểm z,) Tên văn bản] trong câu trả lời."""
    out: list[Citation] = []
    for m in RE_BRACKET.finditer(answer):
        for part in m.group(1).split(";"):
            part = " ".join(part.split())  # tên văn bản có thể bị xuống dòng
            c = RE_CITE.match(part)
            if not c:
                continue
            law = c.group("law").strip().rstrip(".")
            y = RE_YEAR.search(law)
            out.append(Citation(
                raw=f"[{part.strip()}]", article_no=c.group("article").lower(),
                clause_no=int(c.group("clause")) if c.group("clause") else None,
                point=c.group("point"), law_name=law, year=int(y.group(1)) if y else None,
            ))
    return out


def _aliases() -> dict[str, str]:
    try:
        from src.config import load_config

        return load_config()["data"].get("name_aliases") or {}
    except Exception:  # noqa: BLE001 - kiểm tra trích dẫn không được hỏng vì thiếu config
        return {}


def _expand_abbrev(name: str, aliases: dict[str, str]) -> str:
    """Mở rộng viết tắt, so khớp không phân biệt "đ"/"d" (vd "BLLĐ" khớp khoá "blld")."""
    keys = {k.replace("đ", "d"): v for k, v in aliases.items()}
    return " ".join(keys.get(w.lower().replace("đ", "d"), w) for w in name.split())


def _law_matches(cited: str, art: dict[str, Any], aliases: dict[str, str]) -> bool:
    law_id = str(art.get("law_id") or "")
    if law_id and norm_text(law_id) in norm_text(cited):
        return True
    a = norm_law_name(_expand_abbrev(cited, aliases), aliases)
    b = norm_law_name(str(art.get("law_title") or ""), aliases)
    if not a or not b:
        return False
    return a == b or b.startswith(a + " ") or a.startswith(b + " ")


def match_citations(answer: str, articles: list[dict[str, Any]],
                    aliases: dict[str, str] | None = None) -> list[tuple[Citation, dict[str, Any] | None, str | None]]:
    """Ghép từng trích dẫn với điều trong ngữ cảnh: [(trích dẫn, điều khớp hoặc None, lý do sai hoặc None)]."""
    aliases = _aliases() if aliases is None else aliases
    out: list[tuple[Citation, dict[str, Any] | None, str | None]] = []
    for c in extract_citations(answer):
        same_law = [a for a in articles if _law_matches(c.law_name, a, aliases)]
        hit: dict[str, Any] | None = None
        reason = None
        if not same_law:
            reason = "văn bản không có trong ngữ cảnh"
        elif c.year is not None and all(a.get("law_year") not in (None, c.year) for a in same_law):
            reason = "sai năm ban hành"
        else:
            arts = [a for a in same_law if str(a["article_no"]).lower() == c.article_no]
            if not arts:
                reason = "điều không có trong ngữ cảnh"
            elif c.clause_no is not None:
                with_clause = [a for a in arts if c.clause_no in (a.get("clauses") or [])]
                if with_clause:
                    hit = with_clause[0]
                else:
                    reason = "khoản không có trong ngữ cảnh"
            else:
                hit = arts[0]
        out.append((c, hit, reason))
    return out


def check_citations(answer: str, articles: list[dict[str, Any]],
                    aliases: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Trả về danh sách trích dẫn KHÔNG khớp ngữ cảnh, mỗi phần tử có thêm trường "reason".

    articles: danh sách điều đã đưa vào ngữ cảnh, mỗi điều là dict có law_id, law_title,
    law_year (có thể None), article_no, clauses (list số khoản, rỗng nếu điều không chia khoản).
    """
    return [{**asdict(c), "reason": reason}
            for c, _, reason in match_citations(answer, articles, aliases) if reason]
