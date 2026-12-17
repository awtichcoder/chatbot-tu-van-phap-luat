"""Kiểm tra hai notebook Colab: JSON đọc được và mọi ô code là Python hợp lệ (bỏ dòng lệnh `!`/`%`)."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

NB_DIR = Path(__file__).resolve().parents[1] / "notebooks"
NOTEBOOKS = sorted(NB_DIR.glob("*.ipynb"))


def code_cells(path: Path) -> list[str]:
    nb = json.loads(path.read_text(encoding="utf-8"))
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_code_cells_parse(path: Path) -> None:
    for i, src in enumerate(code_cells(path)):
        py = "\n".join("" if line.lstrip().startswith(("!", "%")) else line for line in src.splitlines())
        try:
            ast.parse(py)
        except SyntaxError as e:
            pytest.fail(f"{path.name}, ô code thứ {i + 1}: {e}")


def test_llm_eval_notebook_uses_method_everywhere() -> None:
    src = "\n".join(code_cells(NB_DIR / "colab_llm_eval.ipynb"))
    assert 'METHOD = "hybrid"' in src
    # Thư mục kết quả và file tiến độ tách theo phương pháp, để chạy bm25 và hybrid không ghi đè nhau.
    assert 'OUT = f"reports/local_llm/{slug}_{METHOD}"' in src
    assert "{METHOD}_{N_QUESTIONS}" in src
    assert "restore_files(DENSE_SAVE" in src and "save_files(DENSE_SAVE" in src
