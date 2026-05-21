# ADR 001: Monorepo structure

## Status
Accepted

## Context
Interview solution requires coordinated delivery of React UI, Python microservices, Rust agents, Terraform, and Helm.

## Decision
Single monorepo with `apps/`, `services/`, `agents/`, `packages/`, `infra/`.

## Consequences
- Shared schemas in `packages/schemas` and `portal-shared` Python package
- Single CI pipeline; clear ownership boundaries per directory
