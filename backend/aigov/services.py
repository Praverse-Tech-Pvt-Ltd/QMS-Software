"""
Single way to log an AI output. Every caller uses log_ai_output() so every
AiOutputRecord is written the same way. Synchronous; no Celery involved, so
nothing here passes model objects between processes.
"""
import json

from django.conf import settings

from .models import AiOutputRecord

# Response header carrying the AiOutputRecord id of an AI endpoint call.
OUTPUT_ID_HEADER = 'X-AI-Output-Id'


def as_text(value) -> str:
    """Stable text form of a request or response payload."""
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, default=str)


def log_ai_output(*, user, feature, model, prompt_version, input,
                  output, sources=None, outcome=None) -> AiOutputRecord:
    """Write exactly one AiOutputRecord. Raises if the write fails."""
    sources = list(sources or [])
    if outcome is None:
        outcome = (AiOutputRecord.OUTCOME_SHOWN if sources
                   else AiOutputRecord.OUTCOME_NO_SOURCE)
    return AiOutputRecord.objects.create(
        user=user,
        created_by=user,
        feature=feature,
        model=model,
        prompt_version=prompt_version,
        input=as_text(input),
        sources=sources,
        output=as_text(output),
        outcome=outcome,
    )


def log_ai_result(*, user, feature, input, result) -> AiOutputRecord:
    """Log an AiResult returned by a seam in shared/ai/seams.py."""
    return log_ai_output(
        user=user,
        feature=feature,
        model=result.meta.get('model', settings.AI_STUB_MODEL),
        prompt_version=result.prompt_version,
        input=input,
        output=result.text,
        sources=result.sources,
        outcome=result.outcome,
    )


def remark_model_label() -> str:
    """
    Model label for /ai/remark/, mirroring the priority chain in
    shared/ai/remark_generator.py (local LLM, then Anthropic, then stub).
    If the local LLM fails and the helper falls through, the label still
    names the first configured tier (the helper does not report which ran).
    """
    from shared.ai import remark_generator
    if remark_generator.LOCAL_LLM_URL:
        return settings.AI_LOCAL_LLM_MODEL
    if remark_generator.ANTHROPIC_KEY:
        return settings.AI_ANTHROPIC_MODEL
    return settings.AI_STUB_MODEL
