# Enterprise AI IT Operations Copilot

An AI-powered IT support and incident management platform featuring secure employee workspaces, administrator controls, retrieval-augmented generation, automated incident analysis, and human-in-the-loop engineer reviews.

## Live Demo

- [Public Application](https://huggingface.co/spaces/nikamrahul/enterprise-ai-it-copilot)
- [Backend Health](https://enterprise-genai-platform-6xrg.onrender.com/healthz)
- [GitHub Repository](https://github.com/nikamrahul173-sudo/enterprise-genai-platform)

## Enterprise Deployment

- [Enterprise Workspace (Private)](https://huggingface.co/spaces/nikamrahul/enterprise-it-copilot)
- [Enterprise Backend Health](https://enterprise-it-copilot-ct2e.onrender.com/healthz)
- Backend hosting: Render
- Frontend hosting: Hugging Face Spaces
- Persistent database: Neon PostgreSQL
- Database persistence verified after backend redeployment.
- Enterprise source branch: feature/employee-auth-rbac

Authorized access is required for the private enterprise workspace.

## Project Status

- Phase 1: Public cloud demonstration deployed.
- Phase 2: Enterprise authentication, role-based workspaces and persistent PostgreSQL storage deployed and verified.
- Automated regression tests: 142 passed.
- Enterprise cloud deployment: Successfully deployed and verified.

This project is a portfolio demonstration, not a production-ready enterprise system.

## Key Features

### Employee Workspace

- Secure employee registration and login.
- JWT-based authentication.
- General AI troubleshooting assistant.
- Enter key submission and Shift + Enter multiline input.
- Mobile-responsive user interface.
- Document-based knowledge assistant with source references.
- Personal IT support ticket creation and tracking.
- Employee-level ticket ownership and data isolation.

### Administrator Workspace

- Centralized IT support dashboard.
- Organization-wide ticket management.
- Ticket status management.
- AI-powered incident classification and analysis.
- Engineer approval and rejection workflow.
- Authenticated reviewer identity.
- PDF knowledge base management.
- Document upload, retrieval and deletion.

### Security and AI Governance

- Role-based access control enforced by backend APIs.
- Bcrypt password hashing.
- Expiring JWT access tokens.
- Registration-code protection.
- Authentication rate limiting.
- Authenticated enterprise AI request quotas.
- Separate public demo and enterprise database configurations.
- Rule-based AI output safety guardrails.
- Mandatory human review of AI ticket analysis.
- Environment-based secret management.
- Restricted public demo write operations.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Cloud LLM | Groq, GPT-OSS 20B |
| Cloud RAG | PostgreSQL / SQLite keyword-based retrieval |
| Local LLM | Ollama, Qwen 2.5 |
| Local Vector Database | ChromaDB |
| Authentication | JWT, bcrypt |
| Database | Neon PostgreSQL (enterprise), SQLite (public demo and local) |
| Cloud PDF Processing | pypdf |
| Testing | pytest, FastAPI TestClient |
| Frontend Hosting | Hugging Face Spaces |
| Backend Hosting | Render |
| Version Control | Git, GitHub |

## Enterprise Architecture

```mermaid
flowchart TD
    E[Employee] --> UI
    A[Administrator] --> UI
    UI[Hugging Face Frontend] --> API[FastAPI - Render]

    API --> AUTH[JWT Authentication and RBAC]

    AUTH --> CHAT[AI Assistant]
    AUTH --> RAG[Knowledge Assistant]
    AUTH --> TICKET[Ticket Management]
    AUTH --> DOC[Document Management]

    CHAT --> QUOTA[AI Request Quotas]
    RAG --> QUOTA
    TICKET --> TRIAGE[AI Incident Analysis]
    TRIAGE --> QUOTA

    QUOTA --> LLM[Groq GPT-OSS 20B]
    LLM --> SAFE[AI Safety Guardrails]

    SAFE --> RESPONSE[AI Response]
    SAFE --> REVIEW[Human Engineer Review]
    REVIEW --> TICKET

    AUTH --> DB[(Neon PostgreSQL)]
    TICKET --> DB
    DOC --> DB
    RAG --> DB

    DB --- USERS[Users]
    DB --- RECORDS[Tickets and Reviews]
    DB --- KB[Documents and Text Chunks]
```

The architecture illustrates the logical enterprise components and security controls.

## Application Modes

| Capability | Public Demo | Enterprise |
|---|---|---|
| General AI assistant | Yes | Yes |
| Knowledge assistant | Yes | Yes |
| Synthetic demo tickets | Yes | No |
| Employee authentication | No | Yes |
| Personal ticket workspace | No | Yes |
| Administrator workspace | Restricted API operations | Yes |
| Role-based authorization | No | Yes |
| Database isolation | Yes | Yes |

Public demo and enterprise modes must not be enabled simultaneously.

## Local Enterprise Installation

### Prerequisites

- Python 3.13
- Git
- Modern web browser
- Groq API key for AI functionality

### Clone and install

```powershell
git clone -b feature/employee-auth-rbac https://github.com/nikamrahul173-sudo/enterprise-genai-platform.git
cd enterprise-genai-platform

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements-render.txt
python -m pip install pytest
```

### Configure enterprise mode

```powershell
$env:ENTERPRISE_MODE = "1"
$env:PUBLIC_DEMO_MODE = "0"
$env:CLOUD_DB_BACKEND = "sqlite"

$env:CLOUD_TICKETS_DB = "data/enterprise_tickets.db"
$env:CLOUD_RAG_DB = "data/enterprise_rag.db"
$env:CLOUD_USERS_DB = "data/cloud_users.db"

$env:JWT_SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")

$env:EMPLOYEE_REGISTRATION_CODE = (python -c "import secrets; print(secrets.token_urlsafe(24))")

$secureKey = Read-Host "Enter Groq API Key" -AsSecureString
$env:GROQ_API_KEY = [System.Net.NetworkCredential]::new("", $secureKey).Password
Remove-Variable secureKey
```

Keep secrets private. Reuse a securely stored JWT secret when restarting an existing installation.

### Create an administrator

```powershell
python -m scripts.create_admin
```

### Start the backend

```powershell
python -m uvicorn backend.app.cloud_main:app --host 127.0.0.1 --port 8000
```

### Start the frontend

For local backend testing, set API_URL in frontend/enterprise.js to http://127.0.0.1:8000. Restore the deployed URL before publishing.

In another terminal:

```powershell
python -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

Open:

- Enterprise workspace: http://127.0.0.1:5500/enterprise.html
- API documentation: http://127.0.0.1:8000/docs
- Backend health: http://127.0.0.1:8000/healthz

## Automated Testing

Install the full development dependencies before running the complete suite.

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
```

Latest verified result:

```text
142 passed, 2 warnings in 41.81s
```

Test coverage includes:

- Authentication and authorization.
- Employee ticket ownership.
- Administrator permissions.
- Application startup validation.
- Database configuration isolation.
- Authentication and AI rate limiting.
- AI output guardrails.
- RAG error handling.
- API integration and quota accounting.

AI integration tests use mocked provider responses to avoid external API costs.

## Human-in-the-Loop Workflow

1. Employee creates an IT support ticket.
2. Administrator reviews the ticket.
3. AI generates incident analysis and troubleshooting recommendations.
4. Safety guardrails inspect the generated recommendations.
5. An authorized administrator approves or rejects the analysis.
6. Ticket status is updated manually.
7. Dashboard statistics reflect the recorded workflow.

The application does not automatically execute infrastructure commands.

## Application Screenshots

### AI Assistant

![AI Assistant](screenshots/ai-assistant.png)

### Ticket Management

![Ticket Management](screenshots/ticket-management.png)

### Knowledge Base

![Knowledge Base](screenshots/knowledge-base.png)

### Dashboard

![Dashboard](screenshots/dashboard.png)

### Cloud RAG

![Cloud RAG](screenshots/cloud-rag-knowledge-base.png)

These screenshots include earlier application versions.

## Known Limitations

- Render Free hosting can experience cold starts.
- Public demo SQLite storage is non-durable. Enterprise data persists in Neon PostgreSQL.
- AI safety guardrails are rule-based and cannot guarantee complete protection.
- AI-generated recommendations require qualified human verification.
- Cloud RAG currently uses keyword retrieval rather than vector embeddings.
- Rate limits are maintained in process memory.
- Review records are not a complete immutable audit trail.
- Enterprise frontend access is private. Actual iOS device compatibility remains unverified.
- Real confidential enterprise data should not be used in the public demo.

## Future Enhancements

- Automated database backup and recovery testing.
- Redis-backed distributed rate limiting.
- Enterprise SSO integration.
- Complete audit logging.
- Enhanced retrieval evaluation.
- Automated browser testing.
- Containerized deployment.

## Project Purpose

This project demonstrates practical skills in Generative AI engineering, enterprise application security, REST API development, retrieval-augmented generation, incident management, automated testing, cloud deployment and responsible AI governance.
