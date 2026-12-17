"""Test provider hf_local (model mở chạy local bằng transformers) với tokenizer/model giả: không cần GPU, torch."""
from __future__ import annotations

import pytest

pytest.importorskip("httpx")
pytest.importorskip("openai")
pytest.importorskip("dotenv")

import src.llm.client as client  # noqa: E402
from src.config import load_config  # noqa: E402
from src.llm.providers import JSON_HINT, HFLocalProvider, build_chat_prompt, make_provider  # noqa: E402


class FakeIds:
    def __init__(self, ids: list[int]) -> None:
        self.ids = ids
        self.shape = (1, len(ids))

    def to(self, device):  # noqa: ARG002
        return self


class FakeTok:
    chat_template = "có template"
    pad_token_id = None
    eos_token_id = 0

    def __init__(self) -> None:
        self.messages = None
        self.text = None

    def apply_chat_template(self, messages, tokenize, add_generation_prompt):
        assert tokenize is False and add_generation_prompt is True
        self.messages = messages
        return "|".join(m["content"] for m in messages) + "|<assistant>"

    def __call__(self, text, return_tensors, add_special_tokens):
        assert return_tensors == "pt" and add_special_tokens is False
        self.text = text
        return {"input_ids": FakeIds(list(range(len(text.split()))))}

    def decode(self, ids, skip_special_tokens):
        assert skip_special_tokens
        return "  " + " ".join(f"t{i}" for i in ids) + "\n"


class FakeModel:
    device = "cpu"

    def __init__(self) -> None:
        self.kw = None

    def generate(self, input_ids, **kw):
        self.kw = kw
        return [input_ids.ids + [7, 8, 9]]


def _provider(**over) -> HFLocalProvider:
    llm = load_config()["llm"]
    prov = make_provider("hf_local", {**llm, "hf_local": {**llm["hf_local"], **over}})
    prov._tok, prov._model = FakeTok(), FakeModel()  # load() thấy đã nạp -> không tải model thật
    return prov


def test_config_has_hf_local():
    c = load_config()["llm"]["hf_local"]
    assert c["model_id"] == "Qwen/Qwen2.5-7B-Instruct" and c["load_in_4bit"] is True
    assert c["pricing"] == {"input_per_1m": 0.0, "output_per_1m": 0.0}


def test_generate_returns_only_new_tokens():
    prov = _provider()
    text, usage, model = prov.generate("Bạn là trợ lý.", "Câu hỏi: a b c", "low", False)
    assert text == "t7 t8 t9"
    assert usage == {"input_tokens": len(prov._tok.text.split()), "output_tokens": 3}
    assert model == "Qwen/Qwen2.5-7B-Instruct"
    assert prov._tok.messages == [{"role": "system", "content": "Bạn là trợ lý."},
                                  {"role": "user", "content": "Câu hỏi: a b c"}]
    kw = prov._model.kw
    assert kw["do_sample"] is False and "temperature" not in kw
    assert kw["max_new_tokens"] == 768 and kw["pad_token_id"] == 0  # không có pad -> dùng eos


def test_generate_sampling_and_json_hint():
    prov = _provider(temperature=0.3, max_new_tokens=50)
    prov.generate("Chấm điểm.", "x", "low", True)
    assert prov._tok.messages[0]["content"] == "Chấm điểm." + JSON_HINT
    assert prov._model.kw["do_sample"] is True and prov._model.kw["temperature"] == 0.3
    assert prov._model.kw["max_new_tokens"] == 50


def test_generate_rejects_too_long_prompt():
    prov = _provider(max_input_tokens=3)
    with pytest.raises(ValueError, match="max_input_tokens"):
        prov.generate("một hai", "ba bốn năm", "low", False)
    assert prov._model.kw is None  # không gọi model


def test_model_env_override_and_pricing(monkeypatch):
    prov = _provider()
    monkeypatch.setenv("HF_LOCAL_MODEL", "Qwen/Qwen2.5-3B-Instruct")
    assert prov.model == "Qwen/Qwen2.5-3B-Instruct"
    assert prov.pricing() == {"input_per_1m": 0.0, "output_per_1m": 0.0}
    assert prov.is_retryable(RuntimeError("CUDA out of memory")) is False


def test_build_chat_prompt_without_template():
    class NoTemplate:
        chat_template = None

    assert build_chat_prompt(NoTemplate(), "HỆ", "NGƯỜI DÙNG") == "HỆ\n\nNGƯỜI DÙNG\n\n"


def test_llm_provider_env_and_call_llm(monkeypatch, tmp_path):
    real = client.resolve_path
    monkeypatch.setattr(client, "resolve_path",
                        lambda k: tmp_path / k if k in ("usage_log", "cache_dir") else real(k))
    monkeypatch.setattr(client, "_providers", {})
    monkeypatch.setenv("LLM_PROVIDER", "hf_local")
    prov = client.get_provider()
    assert isinstance(prov, HFLocalProvider)
    prov._tok, prov._model = FakeTok(), FakeModel()
    r = client.call_llm("answer.txt", "Câu hỏi: nghỉ việc", use_cache=True)
    assert r["text"] == "t7 t8 t9" and r["provider"] == "hf_local" and r["cost_usd"] == 0.0
    assert r["cached"] is False
    prov._model = None  # lượt hai phải lấy từ cache, không nạp model
    monkeypatch.setattr(prov, "load", lambda: pytest.fail("phải lấy từ cache"))
    assert client.call_llm("answer.txt", "Câu hỏi: nghỉ việc", use_cache=True)["cached"] is True
    assert "hf_local" in (tmp_path / "usage_log").read_text(encoding="utf-8")
