import json
import os
import re
import typing
from typing import TypeVar, Type

import ollama
from dotenv import load_dotenv
from json_repair import repair_json as _json_repair
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)

_DEFAULT_HOST = "http://localhost:11434"
_DEFAULT_MODEL = "qwen2.5-coder:14b"




def _fmt_ms(ms: int) -> str:
    if ms < 1000:
        return f"{ms}ms"
    s, rem = divmod(ms, 1000)
    return f"{s}s {rem}ms" if rem else f"{s}s"


def _type_placeholder(annotation: object, field_name: str = "") -> object:
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    if origin is list:
        inner = _type_placeholder(args[0]) if args else "<value>"
        return [f"<{field_name} item 1>", f"<{field_name} item 2>", f"<{field_name} item 3>"] if isinstance(inner, str) else [inner]
    if annotation is str:
        return f"<{field_name}>"
    if annotation is float:
        return 0.0
    if annotation is int:
        return 0
    if annotation is bool:
        return False
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return json.loads(_build_template(annotation))
    return "<value>"


def _build_template(schema: Type[BaseModel]) -> str:
    template = {name: _type_placeholder(f.annotation, name) for name, f in schema.model_fields.items()}
    return json.dumps(template, indent=2)


def _extract_json(content: str) -> str:
    # Strip markdown code fences wherever they appear
    if "```" in content:
        m = re.search(r'```(?:json)?\s*([\s\S]*?)```', content)
        if m:
            return m.group(1).strip()
    # Fallback: grab the outermost {...} block
    m = re.search(r'\{[\s\S]*\}', content)
    if m:
        return m.group(0)
    return content




class LLMClient:
    def __init__(
        self,
        host: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
    ):
        self.host = host or os.getenv("OLLAMA_HOST", _DEFAULT_HOST)
        self.model = model or os.getenv("OLLAMA_MODEL", _DEFAULT_MODEL)
        _key = api_key or os.getenv("OLLAMA_API_KEY")
        _headers = {"Authorization": f"Bearer {_key}"} if _key else {}
        self._client = ollama.Client(host=self.host, headers=_headers)
        self.total_calls: int = 0
        self.total_retries: int = 0
        self.total_prompt_tokens: int = 0
        self.total_gen_tokens: int = 0
        self.total_time_ms: float = 0.0
        self.on_response: typing.Callable[[dict], None] | None = None

    def verify_connection(self) -> None:
        """Raises RuntimeError if the server is unreachable or the model is not available."""
        try:
            response = self._client.list()
        except Exception as exc:
            raise RuntimeError(f"Cannot reach Ollama at {self.host}\n  {exc}") from exc

        available = [m.model for m in response.models]
        if self.model not in available:
            names = ", ".join(available) if available else "(none)"
            raise RuntimeError(
                f"Model '{self.model}' not found on {self.host}\n"
                f"  Available: {names}\n"
                f"  Run: ollama pull {self.model}"
            )

    def _accumulate(self, response: ollama.ChatResponse) -> None:
        self.total_calls += 1
        self.total_prompt_tokens += response.prompt_eval_count or 0
        self.total_gen_tokens += response.eval_count or 0
        self.total_time_ms += (response.total_duration or 0) / 1e6

    def _log_response(self, label: str, response: ollama.ChatResponse, attempt: int = 0) -> None:
        total_ms = (response.total_duration or 0) / 1e6
        load_ms = (response.load_duration or 0) / 1e6
        prompt_tokens = response.prompt_eval_count or 0
        prompt_ms = (response.prompt_eval_duration or 0) / 1e6
        gen_tokens = response.eval_count or 0
        gen_ms = (response.eval_duration or 0) / 1e6
        tok_per_sec = gen_tokens / gen_ms * 1000 if gen_ms > 0 else (gen_tokens / total_ms * 1000 if total_ms > 0 else 0)
        done_reason = response.done_reason or "?"

        if self.on_response:
            self.on_response({
                "label": label,
                "time_ms": round(total_ms),
                "load_ms": round(load_ms),
                "prompt_tokens": prompt_tokens,
                "prompt_ms": round(prompt_ms),
                "gen_tokens": gen_tokens,
                "tok_per_s": tok_per_sec,
                "stop_reason": done_reason,
                "attempt": attempt,
            })
        else:
            cold_start = f"  ⚠ model load: {_fmt_ms(round(load_ms))}" if load_ms > 500 else ""
            truncated = "  ⚠ hit token limit (output may be cut off)" if done_reason == "length" else ""
            retry_tag = f"  [retry {attempt}]" if attempt > 0 else ""
            print(
                f"  [{label}]{retry_tag} "
                f"Total: {_fmt_ms(round(total_ms))}  |  "
                f"Model load: {_fmt_ms(round(load_ms))}  |  "
                f"Tokens in prompt: {prompt_tokens} ({_fmt_ms(round(prompt_ms))})  |  "
                f"Tokens generated: {gen_tokens} ({tok_per_sec:.1f} tok/s)  |  "
                f"Stop reason: {done_reason}"
                f"{cold_start}{truncated}"
            )

    def chat(self, system: str, user: str, label: str = "chat") -> str:
        response = self._client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        self._log_response(label, response)
        self._accumulate(response)
        return response["message"]["content"]

    def chat_structured(
        self,
        system: str,
        user: str,
        schema: Type[T],
        label: str = "",
        num_ctx: int = 8192,
        num_predict: int = 4096,
    ) -> T:
        template = _build_template(schema)
        field_names = ", ".join(schema.model_fields.keys())
        base_system = (
            f"{system}\n\n"
            f"Respond ONLY with a JSON object. Every field is required — do not omit any.\n"
            f"Required fields: {field_names}\n"
            f"Use this exact structure and replace every placeholder with real content:\n{template}"
        )
        log_label = label or schema.__name__
        last_exc: Exception | None = None
        last_content: str = ""
        for attempt in range(3):
            augmented_system = base_system
            if attempt > 0:
                augmented_system += "\nIMPORTANT: Be concise. Keep all text values under 150 words each."
            response = self._client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": augmented_system},
                    {"role": "user", "content": user},
                ],
                format="json",
                options={"num_ctx": num_ctx, "num_predict": num_predict},
            )
            self._log_response(log_label, response, attempt=attempt)
            self._accumulate(response)
            try:
                content = response["message"]["content"]
                last_content = content
                obj = _json_repair(_extract_json(content), return_objects=True)
                return schema.model_validate(obj)
            except Exception as exc:
                self.total_retries += 1
                print(f"  [{log_label}] ⚠ JSON parse failed (attempt {attempt + 1}/3): {exc}")
                last_exc = exc
        preview = last_content[:300] + ("…" if len(last_content) > 300 else "")
        raise RuntimeError(
            f"[{log_label}] failed to produce valid {schema.__name__} after 3 attempts.\n"
            f"Last error: {last_exc}\n"
            f"Model output ({len(last_content)} chars): {preview}"
        ) from last_exc
