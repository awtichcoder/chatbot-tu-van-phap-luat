"""Ghép trích dẫn trong hdpl (cột citations) với văn bản trong kho luật UTS_VLC.

Cột citations rất bẩn: tên luật bị cụt ("Xử lý vi phạm hành"), viết hoa lẫn lộn, viết tắt (BHXH),
hơn nửa số trích dẫn Luật/Bộ luật có law_name rỗng. Xử lý:
1. Với mỗi trích dẫn cấp điều (kind=provision, law_type Luật/Bộ luật/Hiến pháp), tìm trong câu trả lời
   chuỗi "Điều N <xuống dòng/khoảng trắng> (Bộ) luật Tên [năm] YYYY" để lấy tên đầy đủ + năm.
   Bỏ qua "Điều N của Luật này" (tham chiếu nội bộ trong đoạn luật được trích).
2. Chuẩn hoá tên, ghép với tiêu đề văn bản: khớp chính xác -> khớp tiền tố duy nhất -> bỏ dần từ cuối.
3. Chọn phiên bản: có năm -> đúng năm ban hành; không có năm -> bản mới nhất đã có hiệu lực
   tại thời điểm đăng câu hỏi (năm ban hành + lag <= năm đăng).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

import pandas as pd

LAW_TYPE_TO_DOC = {"Luật": "law", "Bộ luật": "code", "Hiến pháp": "constitution"}
RE_YEAR = re.compile(r"(?:\s+năm)?\s+((?:19|20)\d{2})\b")
NAME_STOP = re.compile(
    r"\s*(?:\n|,|;|:|\(|\)|“|”|\"|\.(?:\s|$)|\s+(?:quy định|có quy định|được|thì|như sau|"
    r"hướng dẫn|sửa đổi|hiện hành|số\s+\d)\b)"
)
DROP_TAIL_WORDS = {"và", "thực", "hiện", "của", "về", "mới", "năm", "này", "thi", "hành"}


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[“”\"'()\[\].,;:–\-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_law_name(name: str, aliases: dict[str, str]) -> str:
    n = norm_text(name)
    n = re.sub(r"^(?:bộ luật|luật)\s+", "", n)
    n = re.sub(r"\b(?:sửa đổi(?: bổ sung)?|hiện hành)\b", " ", n)
    n = re.sub(r"\b(?:năm\s+)?(?:19|20)\d{2}\b", " ", n)
    n = " ".join(aliases.get(w, w) for w in n.split())
    return re.sub(r"\s+", " ", n).strip()


@dataclass
class LawIndex:
    """Danh mục văn bản đích (đã bỏ luật 'sửa đổi, bổ sung một số điều')."""
    docs: pd.DataFrame  # cột: law_id, core, doc_type, year

    @classmethod
    def build(cls, laws: pd.DataFrame, aliases: dict[str, str]) -> "LawIndex":
        d = laws[~laws["title"].str.lower().str.contains("sửa đổi, bổ sung|sửa đổi một số|sửa đổi \\d+",
                                                          regex=True)].copy()
        d["core"] = d["title"].map(lambda t: norm_law_name(t, aliases))
        d = d.rename(columns={"id": "law_id", "type": "doc_type"})
        cols = ["law_id", "core", "doc_type", "year", "effective_date", "title"]
        return cls(d[cols].reset_index(drop=True))

    def _candidates(self, name: str, doc_type: str) -> pd.DataFrame:
        """Khớp chính xác; tên bị cụt -> khớp tiền tố duy nhất (chỉ với tên gốc);
        tên có đuôi thừa ("quản lý thuế thực hiện") -> bỏ dần từ cuối rồi khớp CHÍNH XÁC."""
        pool = self.docs[self.docs["doc_type"] == doc_type]
        empty = pool.iloc[0:0]
        exact = pool[pool["core"] == name]
        if len(exact):
            return exact
        pref = pool[pool["core"].str.startswith(name + " ")]
        if len(pref):
            return pref if pref["core"].nunique() == 1 else empty  # mơ hồ (vd "phòng") -> bỏ
        words = name.split()
        while len(words) > 2 or (words and words[-1] in DROP_TAIL_WORDS):
            words = words[:-1]
            exact = pool[pool["core"] == " ".join(words)]
            if len(exact):
                return exact
        return empty

    def match(self, name: str, law_type: str, year: int | None, q_date: str | None) -> str | None:
        key = (name, law_type, year, q_date)
        memo: dict[tuple[Any, ...], str | None] = self.__dict__.setdefault("_memo", {})
        if key not in memo:
            memo[key] = self._match(name, law_type, year, q_date)
        return memo[key]

    def _match(self, name: str, law_type: str, year: int | None, q_date: str | None) -> str | None:
        doc_type = LAW_TYPE_TO_DOC.get(law_type)
        if not doc_type:
            return None
        if doc_type == "constitution":
            cands = self.docs[self.docs["doc_type"] == "constitution"]
        else:
            if not name:
                return None
            cands = self._candidates(name, doc_type)
        if cands.empty:
            return None
        if year is not None:
            hit = cands[cands["year"] == year]
            return str(hit.iloc[0]["law_id"]) if len(hit) else None
        if q_date is None:
            return None
        ok = cands[cands["effective_date"].notna() & (cands["effective_date"] <= q_date)]
        if ok.empty:
            return None
        return str(ok.sort_values("effective_date").iloc[-1]["law_id"])


def find_name_in_answer(answer: str, article: str, law_type: str) -> tuple[str, int | None] | None:
    """Tìm 'Điều {article} ... {law_type} <Tên> [năm] YYYY' trong câu trả lời."""
    lt = re.escape(law_type)
    pat = re.compile(rf"Điều\s+{re.escape(article)}(?![\d])[\s,]*(?:của\s+)?({lt}\s+[^\n]{{2,160}})",
                     re.IGNORECASE)
    for m in pat.finditer(answer):
        tail = m.group(1)
        if re.match(rf"{lt}\s+này\b", tail, re.IGNORECASE):
            continue
        body = tail[len(law_type):].strip()
        cut = NAME_STOP.search(body)
        seg = body[:cut.start()] if cut else body
        ym = RE_YEAR.search(" " + seg)
        year = int(ym.group(1)) if ym else None
        name = RE_YEAR.split(" " + seg)[0].strip() if ym else seg.strip()
        if name:
            return name, year
    return None


def extract_pairs(qa: pd.DataFrame, index: LawIndex,
                  aliases: dict[str, str]) -> tuple[pd.DataFrame, dict[str, int]]:
    """Trả về các cặp (qa_id, law_id, article_no, clause_no) và thống kê lý do bị loại."""
    rows: list[dict[str, Any]] = []
    st = {"provision_cits": 0, "law_level": 0, "name_from_answer": 0, "year_known": 0,
          "no_name": 0, "no_match": 0, "matched": 0}
    for r in qa.itertuples(index=False):
        q_date = r.published_date[:10] if isinstance(r.published_date, str) else None
        for c in r.citations:
            if c["kind"] != "provision" or not c["article"]:
                continue
            st["provision_cits"] += 1
            if c["law_type"] not in LAW_TYPE_TO_DOC:
                continue
            st["law_level"] += 1
            raw_name, year = (c["law_name"] or "").strip(), None
            found = find_name_in_answer(r.answer or "", str(c["article"]), c["law_type"])
            if found and (not raw_name or norm_law_name(found[0], aliases).startswith(
                    norm_law_name(raw_name, aliases))):
                if not raw_name:
                    st["name_from_answer"] += 1
                raw_name, year = found
            if c.get("year") and str(c["year"]).isdigit():
                year = int(c["year"])
            if year is not None:
                st["year_known"] += 1
            if not raw_name and c["law_type"] != "Hiến pháp":
                st["no_name"] += 1
                continue
            law_id = index.match(norm_law_name(raw_name, aliases), c["law_type"], year, q_date)
            if law_id is None:
                st["no_match"] += 1
                continue
            st["matched"] += 1
            rows.append({
                "qa_id": r.id, "law_id": law_id, "article_no": str(c["article"]).strip(),
                "clause_no": int(c["clause"]) if c["clause"] and str(c["clause"]).isdigit() else None,
                "cited_name": raw_name, "cited_year": year, "ref": c["ref"],
            })
    return pd.DataFrame(rows), st
