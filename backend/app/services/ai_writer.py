"""AI Writer (Module 8). MOT interface cho 4 nha cung cap (F-08-05).

openai / deepseek / openrouter dung chung dinh dang OpenAI-compatible nen chi
khac base_url. gemini khac dinh dang nen co nhanh rieng. Them nha cung cap moi
= them mot nhanh o day, khong sua router.

Chay BAT DONG BO (F-08-02): router tao job roi tra ve ngay, worker goi run_job().
Khong de nguoi dung cho 30-60 giay truoc mot request HTTP.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc
from app.models import AiJob, Post
from app.services import config_store

log = logging.getLogger("dashpage.ai")

# (provider, base_url mac dinh, model khuyen dung)
PROVIDERS: dict[str, tuple[str, str]] = {
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "deepseek": ("https://api.deepseek.com/v1", "deepseek-chat"),
    "openrouter": ("https://openrouter.ai/api/v1", "openai/gpt-4o-mini"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta", "gemini-2.0-flash"),
}

# F-04-08 — danh sach model cho dropdown; model khuyen dung (PROVIDERS) dung dau.
PROVIDER_MODELS: dict[str, list[str]] = {
    "openai": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"],
    "deepseek": ["deepseek-chat", "deepseek-reasoner"],
    "openrouter": [
        "openai/gpt-4o-mini",
        "openai/gpt-4o",
        "anthropic/claude-sonnet-4",
        "google/gemini-2.0-flash-001",
        "deepseek/deepseek-chat",
    ],
    "gemini": ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-pro"],
}

SYSTEM_PROMPT = (
    "Bạn là biên tập viên nội dung tiếng Việt. Viết bài chuẩn SEO, giọng tự nhiên, "
    "không nhồi từ khóa, không bịa số liệu. Trả về đúng định dạng:\n"
    "TITLE: <tiêu đề>\n\n<nội dung, dùng markdown, có các mục rõ ràng>"
)


@dataclass
class AiResult:
    ok: bool
    title: str = ""
    body: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    message: str = ""

    def __bool__(self) -> bool:
        return self.ok


def split_title(raw: str) -> tuple[str, str]:
    m = re.match(r"\s*TITLE:\s*(.+?)\n(.*)", raw, re.S)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    lines = [ln for ln in raw.strip().splitlines() if ln.strip()]
    if not lines:
        return "", ""
    head = lines[0].lstrip("# ").strip()
    return head, "\n".join(lines[1:]).strip()


async def generate(
    db: AsyncSession, *, prompt: str, target_words: int | None = None
) -> AiResult:
    provider = (await config_store.get(db, "ai_provider", "openai") or "openai").lower()
    api_key = await config_store.get(db, "ai_api_key")
    model = await config_store.get(db, "ai_model") or PROVIDERS.get(provider, ("", ""))[1]
    base_url = await config_store.get(db, "ai_base_url") or PROVIDERS.get(provider, ("", ""))[0]
    words = target_words or await config_store.get_int(db, "ai_target_words", 900)

    if not api_key:
        return AiResult(False, message="Chưa cấu hình API key AI (Cấu hình → AI).")

    user_prompt = f"{prompt}\n\nĐộ dài mong muốn: khoảng {words} từ."

    try:
        if provider == "gemini":
            return await _gemini(base_url, api_key, model, user_prompt)
        return await _openai_compatible(base_url, api_key, model, user_prompt)
    except (httpx.HTTPError, ValueError) as exc:
        return AiResult(False, message=f"Không gọi được AI: {exc}")


async def _openai_compatible(
    base_url: str, api_key: str, model: str, prompt: str
) -> AiResult:
    async with httpx.AsyncClient(timeout=180) as client:
        res = await client.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
            },
        )
        body = res.json()
    if not res.is_success:
        msg = (body.get("error") or {}).get("message", f"HTTP {res.status_code}")
        return AiResult(False, message=msg)
    text = (body.get("choices") or [{}])[0].get("message", {}).get("content", "")
    usage = body.get("usage") or {}
    title, content = split_title(text)
    return AiResult(
        True,
        title=title,
        body=content,
        tokens_in=int(usage.get("prompt_tokens", 0) or 0),
        tokens_out=int(usage.get("completion_tokens", 0) or 0),
    )


async def _gemini(base_url: str, api_key: str, model: str, prompt: str) -> AiResult:
    async with httpx.AsyncClient(timeout=180) as client:
        res = await client.post(
            f"{base_url.rstrip('/')}/models/{model}:generateContent",
            params={"key": api_key},
            json={
                "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                "contents": [{"parts": [{"text": prompt}]}],
            },
        )
        body = res.json()
    if not res.is_success:
        msg = (body.get("error") or {}).get("message", f"HTTP {res.status_code}")
        return AiResult(False, message=msg)
    parts = ((body.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}]
    text = parts[0].get("text", "")
    usage = body.get("usageMetadata") or {}
    title, content = split_title(text)
    return AiResult(
        True,
        title=title,
        body=content,
        tokens_in=int(usage.get("promptTokenCount", 0) or 0),
        tokens_out=int(usage.get("candidatesTokenCount", 0) or 0),
    )


async def test_connection(db: AsyncSession) -> dict:
    """Nut "Kiem Tra Ket Noi AI" (F-04-11)."""
    res = await generate(db, prompt="Trả lời đúng một từ: OK", target_words=5)
    return {
        "ok": res.ok,
        "message": res.message or "Kết nối AI bình thường.",
        "sample": (res.title or res.body)[:120],
    }


async def run_job(db: AsyncSession, job_id: int) -> AiJob:
    """Worker chay mot job. Ghi ket qua vao bai draft da tao san."""
    job = (await db.execute(select(AiJob).where(AiJob.id == job_id))).scalar_one()
    job.status = "running"
    await db.commit()

    res = await generate(db, prompt=job.prompt or "", target_words=job.target_words)

    job.tokens_in = res.tokens_in
    job.tokens_out = res.tokens_out
    job.finished_at = now_utc()
    if not res.ok:
        job.status = "failed"
        job.error = res.message
        await db.commit()
        return job

    job.status = "done"
    job.result_title = res.title
    job.result_body = res.body
    if job.post_id:
        post = (await db.execute(select(Post).where(Post.id == job.post_id))).scalar_one_or_none()
        if post is not None:
            from app.services.content_html import text_word_count, to_post_html

            post.title = res.title or post.title
            # F-G-13: AI viet markdown -> doi sang HTML truoc khi luu, khong thi
            # WordPress hien nguyen ky tu '#', '**'.
            post.body = to_post_html(res.body)
            post.word_count = text_word_count(post.body)
            post.ai_generated = True
            # Tieu de that da co -> slug theo tieu de that (F-G-01).
            from app.services.slug import refresh_post_slug

            await refresh_post_slug(db, post)
    await db.commit()
    return job


def public_config(provider: str, model: str, base_url: str, has_key: bool, words: int) -> dict:
    """GET /ai/config — KHONG lo key (F-08-06)."""
    return {
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "api_key_set": has_key,
        "target_words": words,
        "providers": {
            name: {
                "base_url": url,
                "recommended_model": model_,
                "models": PROVIDER_MODELS.get(name, [model_]),
            }
            for name, (url, model_) in PROVIDERS.items()
        },
    }
