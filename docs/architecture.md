# Architecture

API Security Detective is structured as a **modular monolith** in a single monorepo.

## Core Design Principles

1. **Engine Independence**: `packages/asd-core` (`asd`) contains all OpenAPI parsing, static rule evaluation, authorization policy evaluation, scope/SSRF enforcement, and report generation. It has zero dependencies on FastAPI, SQLAlchemy, Redis, or Next.js.
2. **Strict Separation of Concerns**:
   - `packages/asd-core`: Pure domain models, parsers, analyzers, authorization evaluator, safety/scope guards, and reporters.
   - `packages/asd-cli`: Thin CLI wrapper invoking `asd`.
   - `apps/api`: FastAPI HTTP layer, authentication, tenant isolation, and persistence.
   - `apps/worker`: Background job execution for async analysis and authorized testing.
   - `apps/web`: Next.js presentation layer.
3. **Deterministic, Explainable Findings**: Findings separate `severity` from `confidence`, track explicit `status` and `verification_state`, and store minimal, redacted evidence.
4. **Safe OpenAPI Parsing**: `asd.parsers` validates OpenAPI 3.x JSON/YAML documents with `yaml.safe_load`, enforces byte-size, nesting-depth, and `$ref` recursion limits, terminates circular local references, and rejects all external `$ref` targets to prevent SSRF or arbitrary file reads.
