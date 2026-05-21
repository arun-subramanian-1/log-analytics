# ADR 003: Rule-first, AI-second resolution

## Status
Accepted

## Context
LLM calls add latency and cost; many enterprise failures are known signatures.

## Decision
Tier 1 rule engine (KB match) before Bedrock diagnostic orchestration.

## Consequences
- Confidence threshold gates LLM invocation
- Template fallback when Bedrock disabled or throttled
