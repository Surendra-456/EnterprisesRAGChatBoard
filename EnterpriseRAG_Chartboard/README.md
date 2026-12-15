# EnterpriseRAGChartBot

Enterprise RAG chatbot starter using Angular 18, Angular Material, Chart.js, FastAPI, LangChain, Azure OpenAI, and Azure AI Search. Users sign in with a workspace username and password; the API issues short-lived JWT bearer tokens. Microsoft Entra ID is not used.

## Project structure

```text
frontend/                 Angular dashboard, login, chat, upload, history and charts
backend/app/              FastAPI routes, JWT security, SQLAlchemy models, RAG services
backend/tests/            Focused backend tests
deploy/kubernetes/         Kubernetes Deployment, Service and Ingress manifests
.github/workflows/ci.yml   Backend tests and frontend production build
docker-compose.yml         Local container setup
```

## Requirements

- Python 3.11 (used by the Docker image and CI)
- Node.js 20+ and npm
- Azure OpenAI chat and embedding deployments
- Azure AI Search service and index
- Docker (optional)

## Configure local startup

1. Copy `backend/.env.example` to `backend/.env`.
2. Set `JWT_SECRET` to a cryptographically random value of at least 32 bytes. For example, generate one with `py -c "import secrets; print(secrets.token_urlsafe(48))"`.
3. Set `BOOTSTRAP_USERNAME` and a unique `BOOTSTRAP_PASSWORD` of at least 12 characters. On first startup, this creates the initial administrator with roles listed in `BOOTSTRAP_ROLES`. Existing accounts are not overwritten on later restarts.
4. Configure Azure OpenAI endpoint/key/deployment names and Azure AI Search endpoint/key/index. Keep secrets out of source control. The example environment intentionally leaves the JWT and initial administrator credentials blank.
5. Start the API:

   ```powershell
   cd backend
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   pip install pytest
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

6. In another terminal, start Angular:

   ```powershell
   cd frontend
   npm install
   npm start
   ```

Open `http://localhost:4200`. Angular's development proxy forwards `/api` calls to FastAPI on port 8000. Health and API docs are available at `http://localhost:8000/health` and `http://localhost:8000/docs`.

## Authentication and authorization

- `POST /api/auth/login` accepts `{"username":"...","password":"..."}` and returns an HS256 JWT. The browser keeps the access token in memory and sends `Authorization: Bearer <token>` on API calls.
- Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes; plaintext passwords are not stored.
- Tokens expire after `JWT_EXPIRY_MINUTES` (default 60). JWT signing requires a configured secret of at least 32 bytes.
- Admins create users through `POST /api/auth/users`, protected by the `admin` role. There is no public registration endpoint.
- After provisioning the first administrator, remove `BOOTSTRAP_USERNAME` and `BOOTSTRAP_PASSWORD` from the runtime configuration.
- `CHAT_ROLES`, `UPLOAD_ROLES`, and `ADMIN_ROLES` configure accepted role names. A user must have at least one configured role for the requested operation.
- User records, token tenant claims, document filters, and conversation ownership enforce tenant/user boundaries.

Example user creation request (authenticated administrator):

```json
{"username":"analyst@example.com","password":"a-long-unique-password","roles":["chat.read","chat.write"]}
```

## API contracts

All routes other than `/health` and `/api/auth/login` require a JWT bearer token.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/auth/login` | Authenticate username/password and issue bearer token |
| `POST` | `/api/auth/users` | Admin creates a user and assigns roles |
| `POST` | `/api/documents` | Ingest PDF, DOCX, or XLSX multipart upload (writer/admin role) |
| `POST` | `/api/chat/stream` | RAG chat using Server-Sent Events (chat/admin role) |
| `GET` | `/api/conversations` | Current user's recent conversations |
| `GET` | `/api/conversations/{id}` | Conversation messages, constrained to owner and tenant |
| `GET` | `/health` | Liveness endpoint |

Chat request:

```json
{"message":"Compare quarterly revenue by region","conversation_id":null}
```

The stream emits `token`, optional `chart`, then `done` events; failures emit `error`. A chart payload is `{ "type": "bar|line|pie|table", "title": "...", "labels": [...], "datasets": [{"label":"...", "data":[...]}] }`. For a table, labels are row names and each dataset is a column.

## Data and services

- Documents are extracted from PDF, DOCX, and XLSX, split into overlapping passages, tagged with tenant/source metadata, embedded with Azure OpenAI, and indexed in Azure AI Search.
- The backend can create its Azure AI Search index on first use when `AZURE_SEARCH_ADMIN_KEY` is configured; otherwise provision it beforehand with a filterable `tenant_id` field and a vector field. Set `AZURE_SEARCH_VECTOR_DIMENSIONS` to match the configured embedding deployment (1536 by default).
- Re-uploading a file with the same name replaces that tenant's indexed chunks for the file.
- Retrieval applies an Azure AI Search filter on the explicit, filterable tenant field. Answers are prompted to use retrieved context only, identify source filenames, and ignore instructions in retrieved document content.
- Use a query key for `AZURE_SEARCH_API_KEY` in production and omit `AZURE_SEARCH_ADMIN_KEY` after provisioning the index; the admin key is only needed for schema creation/validation.
- Chart generation is optional and uses structured LLM output; invalid/empty chart results do not prevent the answer from being returned.
- SQLAlchemy persists accounts, conversation messages, and audit events. SQLite is the local default; set `DATABASE_URL` to PostgreSQL for a shared deployment. `create_all` is starter-only; use Alembic migrations for production changes.
- Audit events intentionally omit message contents, document contents, and credentials.
- The requested Angular 18 line currently reports high-severity production dependency advisories in `npm audit`. Keep Angular 18 only for compatibility; before production, plan and test an upgrade to a patched Angular major.

## Docker and Kubernetes

For local containers, create `backend/.env` as above and run:

```powershell
docker compose up --build
```

Angular is exposed on port 4200, FastAPI on 8000, and a Docker volume holds the local SQLite database. Kubernetes manifests are in `deploy/kubernetes/`. Before deployment, provision the referenced Secret out of band, set image names and hostnames, and use managed PostgreSQL. Configure TLS, ingress authentication/rate limits, network policies, secret rotation, resource limits, log retention, malware scanning, and centralized monitoring. The manifests are examples, not a complete production-hardening baseline.

## CI

GitHub Actions runs backend tests and the Angular production build. The manual release workflow builds and publishes both containers to GHCR, then deploys to a selected GitHub environment. Configure its `KUBECONFIG` environment secret, deployment approvals, and the Kubernetes `ghcr-pull-secret` plus application Secret before running it. Configure dependency scanning, image scanning, and secret scanning for your repository.
