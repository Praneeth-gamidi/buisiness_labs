# Project Notes

## Decisions Made

### Phase 0
- Selected single Postgres database with separate table namespaces for all tasks (instead of separate databases) for simpler deployment and easier cross-task analytics.
- Used pgvector/pgvector:pg16 image for Postgres to get pgvector extension pre-installed.
- Task 1 uses Streamlit for screens because it's Python-native and faster to implement than a separate Next.js app.
- Task 2 uses Next.js Pages Router (not App Router) for simpler integration with existing patterns and fewer files to manage.
- Docker Compose includes a separate service for Task 1 screens (task1-screens) to allow both API and UI to run simultaneously.
- Health checks are simple HTTP endpoints for now; more sophisticated checks (database connectivity, model API access) can be added later.

## Dropped Features

See [phase0-plan.md](phase0-plan.md) for the full list of dropped features with reasons.

## Trade-offs

### Architecture
- **Single database vs multiple databases**: Easier deployment and cross-task analytics vs potential coupling between tasks. Given the capstone scope, single database is appropriate.
- **HTTP communication between tasks vs shared library**: HTTP is slower but enforces clean boundaries and allows independent deployment. Shared library would be faster but risks mixing languages and tight coupling.
- **MCP server for Task 1**: Adds value for integration with other tools but increases complexity. Kept as it's a key requirement.

### Technology Choices
- **Streamlit vs React for Task 1 screens**: Streamlit is faster to implement for Python backend but less customizable than React. Given the 4-day timeline, Streamlit is the right choice.
- **Next.js Pages Router vs App Router**: Pages Router is more mature and has simpler patterns for API routes. App Router has more features but a steeper learning curve.
- **uv vs pip for Python**: uv is faster and more modern but has fewer resources online. The performance gain is worth it for local development.

## Open Questions

1. Should we use a reverse proxy (nginx) in front of all services, or expose them directly? Currently exposing directly for simplicity.
2. Should we implement proper authentication for the screens, or just use API keys? Currently using API keys for simplicity.
3. Should we use a message queue (RabbitMQ, Redis) for asynchronous tasks (crawling, image description)? Currently doing everything synchronously for simplicity.
