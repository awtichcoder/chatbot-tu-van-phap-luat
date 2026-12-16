"""Tách văn bản luật thành chunk theo cấu trúc Chương > Điều > Khoản (không cắt theo số ký tự).

Quy tắc:
- Điều: dòng bắt đầu bằng "Điều N." (hoặc "Điều N:"). Một số điều đã gặp trong cùng văn bản
  (thường là điều được trích trong luật sửa đổi) thì coi là nội dung, không mở điều mới.
- Khoản: dòng bắt đầu bằng "N." với N đúng thứ tự (1, 2, 3...) — tránh tách nhầm danh sách lồng.
- Điều không có khoản -> 1 chunk (clause_no = None).
- Đoạn mở đầu của Điều (trước Khoản 1): ngắn thì ghép vào ngữ cảnh từng khoản, dài thì thành chunk riêng.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

RE_ARTICLE = re.compile(r"^\s*\**Điều\s+(\d+[a-zđ]?)\s*(?:[.:]\**\s*(.*)|\**$)")
# Ký tự rác đầu dòng do chuyển HTML -> text (vd " oĐiều 2.", " ·Chương I").
RE_LINE_JUNK = re.compile(r"^\s*(?:[·•▪◦#]+|o(?=\s|Điều|Chương|Mục))\s*")
# Tiêu đề điều bị ngắt dòng giữa chừng: "Điều\n 3.", "Điều 1\n3\n. Bổ nhiệm" (chỉ 1 lần xuống dòng mỗi chỗ).
RE_BROKEN_ARTICLE = re.compile(
    r"(?m)^([ \t]*Điều)((?:[ \t]*\n?[ \t]*\d)+)([a-zđ]?)[ \t]*\n?[ \t]*([.:])")


def _fix_broken_article(m: re.Match[str]) -> str:
    return f"{m.group(1)} {re.sub(r'\s', '', m.group(2))}{m.group(3)}{m.group(4)}"
RE_CHAPTER = re.compile(r"^\s*(?:Chương|CHƯƠNG)\s+([IVXLCDM]+|\d+)\b[\s.:–-]*(.*)$")
RE_SECTION = re.compile(r"^\s*(?:Mục|MỤC)\s+(\d+)\b[\s.:–-]*(.*)$")
RE_PART = re.compile(r"^\s*(?:Phần|PHẦN)\s+(?:thứ|THỨ)\s+\S+(.*)$")
RE_CLAUSE = re.compile(r"^\s*(\d+)\.(?:\s+|$)(.*)$")
RE_POINT = re.compile(r"^\s*([a-zđ]\)|[-+•])\s*")
RE_TRAILER = re.compile(r"^\s*(?:Bộ luật|Luật|Hiến pháp|Nghị quyết) này đã được Quốc hội")


@dataclass
class Chunk:
    chunk_id: str
    law_id: str
    law_title: str
    law_type: str
    law_year: int | None
    chapter: str | None
    section: str | None
    article_no: str
    article_title: str
    clause_no: int | None
    text: str
    embed_text: str = field(default="")


@dataclass
class _Article:
    no: str
    title: str
    chapter: str | None
    section: str | None
    lines: list[str] = field(default_factory=list)


def _clean_block(lines: list[str]) -> str:
    """Gộp dòng bị ngắt giữa câu; giữ xuống dòng trước điểm a), b), gạch đầu dòng."""
    out: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line or line in {"---", "***"} or set(line) <= {"_", "-"}:
            continue
        if out and not RE_POINT.match(line) and not out[-1].endswith((":", ";", ".")):
            out[-1] = f"{out[-1]} {line}"
        else:
            out.append(line)
    return "\n".join(out).strip()


# Lỗi chính tả tiêu đề điều trong dữ liệu nguồn (vd Luật Quản lý nợ công: "Điền 25. Mục đích vay...").
RE_TYPO_ARTICLE = re.compile(r"(?m)^([ \t]*)Điền(\s+\d+[a-zđ]?\s*\.)")


def normalize_content(content: str) -> str:
    content = content.replace("\xa0", " ").replace("\t", " ").replace("\r", "")
    content = RE_TYPO_ARTICLE.sub(r"\1Điều\2", content)
    content = RE_BROKEN_ARTICLE.sub(_fix_broken_article, content)
    return "\n".join(RE_LINE_JUNK.sub("", ln) for ln in content.split("\n"))


def _split_articles(content: str) -> list[_Article]:
    articles: list[_Article] = []
    seen: dict[str, str] = {}  # article_no -> title
    chapter = section = None
    pending: str | None = None  # "chapter" | "section" | "part": dòng kế tiếp là tiêu đề
    for line in normalize_content(content).split("\n"):
        s = line.strip()
        if not s:
            continue
        if RE_TRAILER.match(s):
            break
        if m := RE_ARTICLE.match(s):
            no, title = m.group(1), (m.group(2) or "").strip().strip("*").strip()
            if no in seen and seen[no] == title:
                break  # văn bản bị lặp nguyên bản lần hai -> dừng
            if no not in seen:
                seen[no] = title
                articles.append(_Article(no, title, chapter, section))
                pending = None
                continue
        if m := RE_CHAPTER.match(s):
            chapter, section = f"Chương {m.group(1)}", None
            if m.group(2).strip():
                chapter += f" – {m.group(2).strip()}"
            else:
                pending = "chapter"
            continue
        if m := RE_SECTION.match(s):
            section = f"Mục {m.group(1)}"
            if m.group(2).strip():
                section += f" – {m.group(2).strip()}"
            else:
                pending = "section"
            continue
        if RE_PART.match(s):
            pending = "part"
            continue
        if pending:
            if pending == "chapter" and chapter:
                chapter += f" – {s}"
            elif pending == "section" and section:
                section += f" – {s}"
            pending = None
            continue
        if articles:
            articles[-1].lines.append(line)
    return articles


def _split_clauses(lines: list[str]) -> tuple[list[str], list[tuple[int, list[str]]]]:
    intro: list[str] = []
    clauses: list[tuple[int, list[str]]] = []
    for line in lines:
        m = RE_CLAUSE.match(line)
        if m and int(m.group(1)) == len(clauses) + 1:
            clauses.append((int(m.group(1)), [m.group(2)]))
        elif clauses:
            clauses[-1][1].append(line)
        else:
            intro.append(line)
    return intro, clauses


def chunk_law(law_id: str, title: str, law_type: str, year: int | None, content: str,
              max_intro_chars: int = 400) -> list[Chunk]:
    chunks: list[Chunk] = []

    def add(art: _Article, clause_no: int | None, text: str, ctx: str = "") -> None:
        if not text:
            return
        head = f"{title} – Điều {art.no}. {art.title}".rstrip(". ")
        if clause_no is not None:
            head += f" – Khoản {clause_no}"
        body = f"{ctx}\n{text}" if ctx else text
        chunks.append(Chunk(
            chunk_id=f"{law_id}|{art.no}|{clause_no or 0}", law_id=law_id, law_title=title,
            law_type=law_type, law_year=year, chapter=art.chapter, section=art.section,
            article_no=art.no, article_title=art.title, clause_no=clause_no, text=text,
            embed_text=f"{head}\n{body}",
        ))

    for art in _split_articles(content):
        intro_lines, clauses = _split_clauses(art.lines)
        intro = _clean_block(intro_lines)
        if not clauses:
            add(art, None, intro)
            continue
        ctx = ""
        if intro and len(intro) > max_intro_chars:
            add(art, None, intro)
        else:
            ctx = intro
        for no, cl_lines in clauses:
            add(art, no, _clean_block(cl_lines), ctx)
    # Điều chỉ có tiêu đề, không có nội dung (vd "Điều 5. (được bãi bỏ)") bị bỏ qua ở add().
    return chunks


def chunks_to_records(chunks: list[Chunk]) -> list[dict[str, Any]]:
    return [asdict(c) for c in chunks]
