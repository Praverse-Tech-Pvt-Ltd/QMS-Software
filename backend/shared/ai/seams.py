"""
WP2 AI seams: the five places later work packages plug real AI into.

Every seam is a stub today. A stub either returns outcome 'no source found'
or an honest template that says it is a template. Stubs never invent a
citation, SOP number, or figure. Callers arrive in WP3/6/8; there are no
endpoints for these yet.
"""
from dataclasses import dataclass, field

from django.conf import settings

PROMPT_VERSION = 'stub-0.1'
OUTCOME_NO_SOURCE = 'no source found'
OUTCOME_SHOWN = 'shown'

# User-visible stub texts. Keep in sync with docs/WP2_OVERVIEW.md (PR 2).
PRECEDENT_NO_SOURCE_TEXT = (
    'No source found. Precedent search is not connected yet, so no similar '
    'records can be shown.'
)
SOP_NO_SOURCE_TEXT = (
    'No source found. SOP answering is not connected yet, so no cited answer '
    'is available.'
)
DRAFT_REMARK_TEXT = (
    'TEMPLATE, not an AI-written remark. Remark for {role} on record {ref}: '
    'the reviewer must write this remark.'
)
DRAFT_DOCUMENT_TEXT = (
    'TEMPLATE, not an AI-written draft. Document kind: {kind}. Inputs '
    'provided: {provided}. An author must write the content.'
)
READINESS_TEXT = (
    'TEMPLATE, not an AI-written narrative. Snapshot sections received: '
    '{sections}. A reviewer must write the readiness summary.'
)


@dataclass
class AiResult:
    text: str
    sources: list = field(default_factory=list)  # list[dict]
    outcome: str = OUTCOME_NO_SOURCE
    prompt_version: str = PROMPT_VERSION
    meta: dict = field(default_factory=dict)


def _stub_meta(seam: str) -> dict:
    return {
        'seam': seam,
        'stub': True,
        'model': getattr(settings, 'AI_STUB_MODEL', 'template-stub'),
    }


def _ref(record) -> str:
    """Printable identifier for a model instance, dict or plain value."""
    if isinstance(record, dict):
        return str(record.get('id') or record.get('pk') or 'unidentified record')
    pk = getattr(record, 'pk', None)
    return str(pk if pk is not None else record)


def precedent_search(query: str, filters: dict | None = None) -> AiResult:
    """query + filters -> similar past records (stub: none found)."""
    return AiResult(
        text=PRECEDENT_NO_SOURCE_TEXT,
        meta=_stub_meta('precedent_search'),
    )


def sop_answer(question: str, user=None) -> AiResult:
    """question + user -> cited answer from SOPs (stub: none found)."""
    return AiResult(
        text=SOP_NO_SOURCE_TEXT,
        meta=_stub_meta('sop_answer'),
    )


def draft_remark(record, role: str) -> AiResult:
    """record + approver role -> remark draft (stub: labelled template)."""
    text = DRAFT_REMARK_TEXT.format(role=role or 'reviewer', ref=_ref(record))
    return AiResult(text=text, meta=_stub_meta('draft_remark'))


def draft_document(kind: str, inputs: dict | None = None) -> AiResult:
    """document kind + user inputs -> document draft (stub: labelled template)."""
    provided = ', '.join(sorted((inputs or {}).keys())) or 'none'
    text = DRAFT_DOCUMENT_TEXT.format(kind=kind or 'document', provided=provided)
    return AiResult(text=text, meta=_stub_meta('draft_document'))


def readiness_narrative(snapshot: dict | None = None) -> AiResult:
    """readiness snapshot -> narrative summary (stub: labelled template)."""
    sections = ', '.join(sorted((snapshot or {}).keys())) or 'none'
    return AiResult(
        text=READINESS_TEXT.format(sections=sections),
        meta=_stub_meta('readiness_narrative'),
    )
