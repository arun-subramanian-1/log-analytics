"""AWS Bedrock runtime — production path (real AWS or LocalStack if emulated)."""

from __future__ import annotations

import json
import logging
from typing import Any

import boto3

from portal_shared.config import Settings
from portal_shared.llm.fallback import fallback_diagnostic
from portal_shared.llm.prompts import build_diagnostic_prompt, parse_diagnostic_json
from portal_shared.models import EvidenceItem

logger = logging.getLogger(__name__)


def _bedrock_client(settings: Settings):
    kwargs: dict[str, Any] = {"region_name": settings.aws_region}
    if settings.bedrock_endpoint_url:
        kwargs["endpoint_url"] = settings.bedrock_endpoint_url
    return boto3.client("bedrock-runtime", **kwargs)


def invoke_bedrock_diagnostic(
    settings: Settings,
    case_id: str,
    signature_summary: str,
    evidence_templates: list[EvidenceItem],
    similar_cases: list[str],
) -> dict[str, Any]:
    prompt = build_diagnostic_prompt(
        case_id, signature_summary, evidence_templates, similar_cases
    )
    client = _bedrock_client(settings)
    try:
        response = client.invoke_model(
            modelId=settings.bedrock_model_id,
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 2048,
                "messages": [{"role": "user", "content": prompt}],
            }),
            contentType="application/json",
            accept="application/json",
        )
        body = json.loads(response["body"].read())
        text = body.get("content", [{}])[0].get("text", "{}")
        return parse_diagnostic_json(text)
    except Exception as exc:
        logger.warning("Bedrock invoke failed, using template fallback: %s", exc)
        return fallback_diagnostic(signature_summary, evidence_templates)
