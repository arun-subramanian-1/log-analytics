# Local development: LocalStack + Ollama (no AWS account)

Run the full portal locally without AWS credentials. **S3** uses **LocalStack**; **diagnostic AI** uses **Ollama** instead of Bedrock. Application code paths stay the same — only env vars change.

## Architecture (local)

| Capability | Local substitute | Env |
|------------|------------------|-----|
| S3 raw / artifacts | LocalStack | `AWS_ENDPOINT_URL=http://localhost:4566` |
| Kafka, Postgres, Redis | Docker Compose | (defaults) |
| Diagnostic LLM | Ollama | `LLM_PROVIDER=ollama` |
| Production LLM | AWS Bedrock | `LLM_PROVIDER=bedrock` |

## 1. Start infrastructure

```bash
docker compose up -d
# Creates S3 buckets via scripts/localstack-init.sh
```

## 2. Install and run Ollama

**macOS:**

```bash
brew install ollama
ollama serve   # or run Ollama.app
ollama pull llama3.2
```

**Or Docker (optional profile):**

```bash
docker compose -f docker-compose.yml -f docker-compose.ollama.yml up -d ollama
docker exec -it portal-ollama ollama pull llama3.2
```

## 3. Configure `.env`

```bash
cp .env.example .env
```

Key values:

```bash
AWS_ENDPOINT_URL=http://localhost:4566
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
AGENTS_ENABLED=true
# BEDROCK_ENABLED is legacy; use LLM_PROVIDER instead
```

## 4. Verify Ollama

```bash
curl http://localhost:11434/api/tags
curl http://localhost:8005/health
# Expect: "llm_provider": "ollama"
```

## 5. Test diagnostic agent workflow

```bash
curl -X POST "http://localhost:8005/api/v1/agent/workflow" \
  -H "Content-Type: application/json" \
  -d '{
    "case_id": "demo-case-1",
    "tenant_id": "default-tenant",
    "error_code": "AUTH_TIMEOUT",
    "module": "AuthService"
  }'
```

## Switching to AWS later

Change only environment — no code changes:

```bash
AWS_ENDPOINT_URL=          # unset for real AWS
LLM_PROVIDER=bedrock
BEDROCK_ENABLED=true
# AWS credentials via IAM role / profile
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `Connection refused` on 11434 | Start `ollama serve` |
| Slow first response | Model cold start; pull model ahead of time |
| Invalid JSON from model | Smaller models may drift — retry or use `llama3.2` / `mistral` |
| S3 upload fails | Check LocalStack: `curl http://localhost:4566/_localstack/health` |

## Code reference

- Provider router: `packages/shared-python/src/portal_shared/llm/client.py`
- Ollama HTTP: `packages/shared-python/src/portal_shared/llm/ollama.py`
- Bedrock (prod): `packages/shared-python/src/portal_shared/llm/bedrock.py`
- Agents still call `invoke_diagnostic_llm()` via `RootCauseAgent`
