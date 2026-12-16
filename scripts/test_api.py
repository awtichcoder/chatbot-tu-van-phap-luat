"""Test kết nối LLM theo provider đang chọn (config llm.provider, hoặc --provider).

- openai_compatible: thử CẢ 2 chế độ (responses, chat), mỗi chế độ 1 câu thường + 1 câu JSON,
  rồi tự đặt llm.openai_compatible.api_mode trong config.yaml theo chế độ chạy được.
- ollama: kiểm tra server + model, thử 1 câu thường + 1 câu JSON.

Chạy:  python scripts/test_api.py [--provider openai_compatible|ollama] [--no-set-mode]
Không in API key — chỉ in độ dài và 4 ký tự cuối. Cấu hình sai (vd key = PASTE_KEY_HERE) -> dừng,
không gọi API.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import config_path, load_config  # noqa: E402
from src.llm.client import LLMConfigError, call_llm, check_provider, get_provider, redact  # noqa: E402

PLAIN_INPUT = (
    "<ngu_canh>[1] Bộ luật Lao động 2019 – Điều 35, Khoản 1: Người lao động có quyền "
    "đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước cho người sử dụng lao động "
    "ít nhất 30 ngày nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn "
    "từ 12 tháng đến 36 tháng.</ngu_canh>"
    "<cau_hoi>Tôi làm hợp đồng 2 năm, muốn nghỉ thì phải báo trước bao lâu?</cau_hoi>"
)
JSON_INPUT = "bị đuổi việc không báo trước thì sao"


def run_case(provider: str, mode: str | None, label: str, prompt: str, user_input: str,
             json_mode: bool, expected_model: str, effort: str) -> dict[str, Any]:
    print(f"\n--- [{provider}{'/' + mode if mode else ''}] {label} ---")
    try:
        r = call_llm(prompt, user_input, effort=effort, json_mode=json_mode, provider=provider,
                     api_mode=mode, use_cache=False)
    except Exception as e:  # noqa: BLE001
        print(f"LỖI: {type(e).__name__}: {redact(str(e), provider)[:400]}")
        return {"ok": False}
    ok = bool(r["text"].strip())
    if json_mode and ok:
        try:
            json.loads(r["text"])
        except json.JSONDecodeError:
            ok = False
            print("LỖI: kết quả không phải JSON hợp lệ")
    print("OK" if ok else "LỖI (rỗng/sai định dạng)")
    print(f"model trả về : {r['model']}")
    if r["model"] != expected_model:
        print(f"CẢNH BÁO: model trả về ({r['model']}) khác model gửi đi ({expected_model})")
    print(f"tokens vào/ra: {r['usage']['input_tokens']} / {r['usage']['output_tokens']}")
    print(f"độ trễ       : {r['latency_s']:.2f}s")
    print(f"chi phí ước  : ${r['cost_usd']:.6f}")
    print(f"trích kết quả: {r['text'].strip()[:300]!r}")
    return {"ok": ok, **r}


def set_api_mode(mode: str) -> None:
    """Đặt llm.openai_compatible.api_mode (giữ nguyên comment trong config.yaml)."""
    p = config_path()
    text = p.read_text(encoding="utf-8")
    new, n = re.subn(r"(?m)^(\s+api_mode:\s*)\S+", rf"\g<1>{mode}", text, count=1)
    if n != 1:
        raise RuntimeError("Không tìm thấy dòng api_mode trong config.yaml")
    p.write_text(new, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default=None, help="mặc định: llm.provider trong config")
    ap.add_argument("--no-set-mode", action="store_true", help="không ghi api_mode vào config")
    args = ap.parse_args()
    provider = args.provider or load_config()["llm"]["provider"]
    effort = load_config()["test_api"]["effort"]

    print(f"Provider: {provider}")
    try:
        print(f"Cấu hình : {check_provider(provider)}")
    except LLMConfigError as e:
        print(f"LỖI CẤU HÌNH: {e}\nKhông gọi API.")
        return 2
    model = get_provider(provider).model

    modes: list[str | None] = ["responses", "chat"] if provider == "openai_compatible" else [None]
    results: dict[str, bool] = {}
    for mode in modes:
        plain = run_case(provider, mode, "văn bản (answer.txt)", "answer.txt", PLAIN_INPUT, False,
                         model, effort)
        js = run_case(provider, mode, "JSON mode (rewrite_query.txt)", "rewrite_query.txt", JSON_INPUT,
                      True, model, effort)
        results[mode or provider] = plain["ok"] and js["ok"]

    print("\n=== TỔNG KẾT ===")
    for m, ok in results.items():
        print(f"{m:12s}: {'OK' if ok else 'LỖI'}")
    if not any(results.values()):
        print("Không chế độ nào chạy được — giữ nguyên config.yaml.")
        return 1
    if provider == "openai_compatible":
        chosen = next(m for m in ("responses", "chat") if results.get(m))
        if args.no_set_mode:
            print(f"Chế độ chạy được: {chosen} (không ghi config do --no-set-mode)")
        else:
            set_api_mode(chosen)
            print(f"Đã đặt llm.openai_compatible.api_mode = {chosen} trong {config_path().name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
