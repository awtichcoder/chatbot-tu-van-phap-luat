"""Các nhà cung cấp LLM, chọn qua config llm.provider.

- openai_compatible: OpenAI SDK với base_url + api_key + model lấy từ .env
  (OpenAI chính thức hoặc bất kỳ API tương thích nào). Hai chế độ llm.openai_compatible.api_mode:
  "responses" (client.responses.create) và "chat" (client.chat.completions.create).
- ollama: gọi REST API native của Ollama (POST {host}/api/chat), model đặt trong config.
- hf_local: model mở chạy ngay trong tiến trình Python bằng transformers (4-bit trên GPU),
  dùng trên Colab: notebooks/colab_llm_eval.ipynb.

Mỗi provider trả về (text, usage{input_tokens, output_tokens}, model_trả_về).
KHÔNG ghi/in API key ở bất kỳ đâu.
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

import httpx  # chỉ dùng cho Ollama (openai SDK 3.x dùng gói httpx2 riêng)

if TYPE_CHECKING:
    import openai

PLACEHOLDER_KEY = "PASTE_KEY_HERE"
Result = tuple[str, dict[str, int], str]


class LLMConfigError(RuntimeError):
    """Thiếu/sai cấu hình (API key, base URL, server không chạy, model chưa có...)."""


class Provider(ABC):
    name: str

    def __init__(self, cfg: dict[str, Any], llm_cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.llm_cfg = llm_cfg

    @property
    @abstractmethod
    def model(self) -> str: ...

    @abstractmethod
    def check(self) -> str:
        """Kiểm tra cấu hình, trả về mô tả an toàn để in (không chứa secret)."""

    @abstractmethod
    def generate(self, instructions: str, user_input: str, effort: str, json_mode: bool,
                 mode: str | None = None) -> Result: ...

    def is_retryable(self, e: Exception) -> bool:
        return False

    def redact(self, msg: str) -> str:
        return msg

    @property
    def mode(self) -> str:
        return self.name

    def pricing(self) -> dict[str, float]:
        return self.cfg.get("pricing") or {"input_per_1m": 0.0, "output_per_1m": 0.0}


# ---------------------------------------------------------------- OpenAI-compatible
class OpenAICompatibleProvider(Provider):
    name = "openai_compatible"

    def __init__(self, cfg: dict[str, Any], llm_cfg: dict[str, Any]) -> None:
        super().__init__(cfg, llm_cfg)
        self._client: openai.OpenAI | None = None
        self._chat_reasoning_supported: bool | None = None

    def _key(self) -> str:
        return os.environ.get(self.cfg["api_key_env"], "").strip()

    @property
    def model(self) -> str:
        return os.environ.get(self.cfg["model_env"], "").strip() or self.cfg["default_model"]

    @property
    def mode(self) -> str:
        return self.cfg["api_mode"]

    def check(self) -> str:
        key = self._key()
        if not key:
            raise LLMConfigError(f"{self.cfg['api_key_env']} chưa được đặt trong .env hoặc biến môi trường.")
        if key == PLACEHOLDER_KEY:
            raise LLMConfigError(f"{self.cfg['api_key_env']} vẫn là {PLACEHOLDER_KEY}. "
                                 "Hãy mở .env và thay bằng key thật.")
        base = os.environ.get(self.cfg["base_url_env"], "").strip()
        host = (urlparse(base).hostname or base) if base else "api.openai.com (mặc định)"
        return f"key len={len(key)}, ...{key[-4:]} | base_url host={host} | model={self.model}"

    def client(self) -> openai.OpenAI:
        import openai

        if self._client is None:
            self.check()
            base = os.environ.get(self.cfg["base_url_env"], "").strip() or None
            self._client = openai.OpenAI(api_key=self._key(), base_url=base,
                                         timeout=float(self.llm_cfg["timeout_s"]),
                                         max_retries=0)  # retry do client.py quản lý
        return self._client

    def redact(self, msg: str) -> str:
        key = self._key()
        return msg.replace(key, "***") if key and len(key) >= 8 else msg

    def is_retryable(self, e: Exception) -> bool:
        import openai

        if isinstance(e, (openai.RateLimitError, openai.APIConnectionError, openai.APITimeoutError)):
            return True
        return isinstance(e, openai.APIStatusError) and e.status_code >= 500

    @staticmethod
    def _is_reasoning_param_error(e: Exception) -> bool:
        import openai

        if not isinstance(e, openai.APIStatusError) or e.status_code not in (400, 422):
            return False
        msg = str(e).lower()
        return "reasoning" in msg or "unsupported" in msg or "unrecognized" in msg

    def generate(self, instructions: str, user_input: str, effort: str, json_mode: bool,
                 mode: str | None = None) -> Result:
        mode = mode or self.mode
        if mode == "responses":
            return self._responses(instructions, user_input, effort, json_mode)
        if mode == "chat":
            return self._chat(instructions, user_input, effort, json_mode)
        raise LLMConfigError(f"llm.openai_compatible.api_mode không hợp lệ: {mode}")

    def _responses(self, instructions: str, user_input: str, effort: str, json_mode: bool) -> Result:
        kw: dict[str, Any] = dict(model=self.model, instructions=instructions, input=user_input,
                                  reasoning={"effort": effort})
        if json_mode:
            kw["text"] = {"format": {"type": "json_object"}}
        resp = self.client().responses.create(**kw)
        u = resp.usage
        return resp.output_text, {"input_tokens": getattr(u, "input_tokens", 0) or 0,
                                  "output_tokens": getattr(u, "output_tokens", 0) or 0}, resp.model

    def _chat(self, instructions: str, user_input: str, effort: str, json_mode: bool) -> Result:
        kw: dict[str, Any] = dict(model=self.model, messages=[
            {"role": "system", "content": instructions}, {"role": "user", "content": user_input}])
        if json_mode:
            kw["response_format"] = {"type": "json_object"}
        send = self.cfg.get("chat_send_reasoning_effort", True) and self._chat_reasoning_supported is not False
        if send:
            try:
                resp = self.client().chat.completions.create(**kw, reasoning_effort=effort)
                self._chat_reasoning_supported = True
            except Exception as e:  # noqa: BLE001
                if not self._is_reasoning_param_error(e):
                    raise
                self._chat_reasoning_supported = False  # API không nhận tham số -> bỏ, thử lại
                resp = self.client().chat.completions.create(**kw)
        else:
            resp = self.client().chat.completions.create(**kw)
        u = resp.usage
        return (resp.choices[0].message.content or "",
                {"input_tokens": getattr(u, "prompt_tokens", 0) or 0,
                 "output_tokens": getattr(u, "completion_tokens", 0) or 0}, resp.model)


# ---------------------------------------------------------------- Ollama
class OllamaProvider(Provider):
    name = "ollama"

    @property
    def model(self) -> str:
        return str(self.cfg["model"])

    @property
    def host(self) -> str:
        return str(self.cfg["host"]).rstrip("/")

    def _http(self) -> httpx.Client:
        return httpx.Client(timeout=float(self.llm_cfg["timeout_s"]))

    def check(self) -> str:
        try:
            with self._http() as h:
                r = h.get(f"{self.host}/api/tags")
                r.raise_for_status()
                names = [m.get("name", "") for m in r.json().get("models", [])]
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            raise LLMConfigError(f"Không kết nối được Ollama tại {self.host} — đã chạy `ollama serve` chưa?"
                                 ) from e
        except httpx.TimeoutException as e:
            raise LLMConfigError("Ollama phản hồi chậm. Kiểm tra `ollama list` rồi thử lại.") from e
        except httpx.HTTPError as e:
            raise LLMConfigError(f"Ollama tại {self.host} trả lỗi: {e}") from e
        wanted = self.model if ":" in self.model else f"{self.model}:latest"
        if wanted not in names and self.model not in names:
            raise LLMConfigError(f"Model '{self.model}' chưa có trên Ollama. Chạy: ollama pull {self.model} "
                                 f"(đang có: {', '.join(names) or 'không có model nào'})")
        return f"host={self.host} | model={self.model}"

    def is_retryable(self, e: Exception) -> bool:
        if isinstance(e, (httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout)):
            return True
        return isinstance(e, httpx.HTTPStatusError) and (
            e.response.status_code == 429 or e.response.status_code >= 500)

    def generate(self, instructions: str, user_input: str, effort: str, json_mode: bool,
                 mode: str | None = None) -> Result:
        body: dict[str, Any] = {
            "model": self.model, "stream": False, "keep_alive": self.cfg.get("keep_alive", "5m"),
            "messages": [{"role": "system", "content": instructions},
                         {"role": "user", "content": user_input}],
            "options": {"temperature": self.cfg.get("temperature", 0.2),
                        "num_ctx": self.cfg.get("num_ctx", 8192)},
        }
        if json_mode:
            body["format"] = "json"
        if effort in (self.cfg.get("think_on_effort") or []):
            body["think"] = True
        try:
            with self._http() as h:
                r = h.post(f"{self.host}/api/chat", json=body)
                r.raise_for_status()
                d = r.json()
        except httpx.ConnectError as e:
            raise LLMConfigError(f"Không kết nối được Ollama tại {self.host} — đã chạy `ollama serve` chưa?"
                                 ) from e
        return (d.get("message", {}).get("content", "") or "",
                {"input_tokens": int(d.get("prompt_eval_count") or 0),
                 "output_tokens": int(d.get("eval_count") or 0)}, d.get("model", self.model))


# ---------------------------------------------------------------- Hugging Face local (transformers)
JSON_HINT = "\n\nChỉ trả về đúng một đối tượng JSON hợp lệ, không thêm chữ nào khác."


def build_chat_prompt(tokenizer: Any, system: str, user: str) -> str:
    """Chuỗi prompt theo chat template của model (có lượt assistant đang mở); không có template thì nối thẳng."""
    if getattr(tokenizer, "chat_template", None):
        return tokenizer.apply_chat_template(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            tokenize=False, add_generation_prompt=True)
    return f"{system}\n\n{user}\n\n"


class HFLocalProvider(Provider):
    """Model mở (vd Qwen2.5-7B-Instruct) chạy trong tiến trình bằng transformers.

    Model nạp một lần ở lượt gọi đầu tiên. Có GPU và load_in_4bit: lượng tử hoá 4-bit NF4 (bitsandbytes),
    tính toán fp16 (T4 không hỗ trợ bf16 tốt). Không có GPU: chạy fp32 trên CPU (chỉ hợp với model rất nhỏ).
    temperature 0 = greedy để kết quả lặp lại được. effort không có tác dụng.
    """
    name = "hf_local"

    def __init__(self, cfg: dict[str, Any], llm_cfg: dict[str, Any]) -> None:
        super().__init__(cfg, llm_cfg)
        self._tok: Any = None
        self._model: Any = None

    @property
    def model(self) -> str:
        env = self.cfg.get("model_env")
        return (os.environ.get(env, "").strip() if env else "") or str(self.cfg["model_id"])

    def check(self) -> str:
        try:
            import torch
            import transformers
        except ImportError as e:
            raise LLMConfigError("hf_local cần torch và transformers (pip install torch transformers accelerate"
                                 " bitsandbytes)") from e
        cuda = torch.cuda.is_available()
        quant = bool(self.cfg.get("load_in_4bit", True)) and cuda
        if quant:
            try:
                import bitsandbytes  # noqa: F401
            except ImportError as e:
                raise LLMConfigError("load_in_4bit cần bitsandbytes: pip install bitsandbytes") from e
        dev = torch.cuda.get_device_name(0) if cuda else "CPU"
        return (f"model={self.model} | device={dev} | 4bit={quant} | "
                f"transformers={transformers.__version__}")

    def load(self) -> tuple[Any, Any]:
        """Nạp tokenizer và model (một lần). Trả về (tokenizer, model)."""
        if self._model is None:
            self.check()
            import torch
            import transformers
            from transformers import AutoModelForCausalLM, AutoTokenizer

            ver = tuple(int(x) for x in transformers.__version__.split(".")[:2] if x.isdigit())
            dtype_kw = "dtype" if ver >= (4, 56) else "torch_dtype"
            kw: dict[str, Any] = {}
            if torch.cuda.is_available():
                kw["device_map"] = "auto"
                if self.cfg.get("load_in_4bit", True):
                    from transformers import BitsAndBytesConfig

                    kw["quantization_config"] = BitsAndBytesConfig(
                        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                        bnb_4bit_compute_dtype=torch.float16)
                kw[dtype_kw] = torch.float16
            else:
                kw[dtype_kw] = torch.float32
            self._tok = AutoTokenizer.from_pretrained(self.model)
            self._model = AutoModelForCausalLM.from_pretrained(self.model, **kw).eval()
        return self._tok, self._model

    def is_retryable(self, e: Exception) -> bool:
        return False  # lỗi trong tiến trình (OOM, prompt quá dài) thử lại cũng hỏng như cũ

    def generate(self, instructions: str, user_input: str, effort: str, json_mode: bool,
                 mode: str | None = None) -> Result:
        tok, model = self.load()
        prompt = build_chat_prompt(tok, instructions + (JSON_HINT if json_mode else ""), user_input)
        enc = tok(prompt, return_tensors="pt", add_special_tokens=False)
        n_in = int(enc["input_ids"].shape[-1])
        max_in = self.cfg.get("max_input_tokens")
        if max_in and n_in > int(max_in):
            raise ValueError(f"prompt dài {n_in} token, vượt max_input_tokens={max_in}")
        enc = {k: v.to(model.device) for k, v in enc.items()}
        temp = float(self.cfg.get("temperature", 0.0) or 0.0)
        gen: dict[str, Any] = {"max_new_tokens": int(self.cfg.get("max_new_tokens", 768)),
                               "do_sample": temp > 0}
        if temp > 0:
            gen["temperature"] = temp
        pad = getattr(tok, "pad_token_id", None)
        gen["pad_token_id"] = pad if pad is not None else getattr(tok, "eos_token_id", None)
        try:
            import torch
            ctx: Any = torch.inference_mode()
        except ImportError:  # test với model giả
            from contextlib import nullcontext
            ctx = nullcontext()
        try:
            with ctx:
                out = model.generate(**enc, **gen)
        except Exception as e:
            if type(e).__name__ == "OutOfMemoryError":
                import torch

                torch.cuda.empty_cache()  # giải phóng để câu sau vẫn chạy được
            raise
        new = out[0][n_in:]
        text = tok.decode(new, skip_special_tokens=True).strip()
        return text, {"input_tokens": n_in, "output_tokens": int(len(new))}, self.model


PROVIDERS: dict[str, type[Provider]] = {"openai_compatible": OpenAICompatibleProvider,
                                        "ollama": OllamaProvider,
                                        "hf_local": HFLocalProvider}


def make_provider(name: str, llm_cfg: dict[str, Any]) -> Provider:
    if name not in PROVIDERS:
        raise LLMConfigError(f"llm.provider không hợp lệ: {name!r} (chọn một trong {list(PROVIDERS)})")
    return PROVIDERS[name](llm_cfg.get(name) or {}, llm_cfg)
