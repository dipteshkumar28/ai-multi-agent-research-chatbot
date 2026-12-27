
# AI Multi-Agent Research Assistant

A full-stack AI-powered research assistant built using LangGraph, LangChain, Google Gemini, FastAPI, React.js, and MongoDB.

The application orchestrates research planning, information synthesis, report generation, a research-challenger stage, and review. It includes optional persistent researcher memory, real-time progress streaming, and PDF export.

---

## Features

- Multi-agent orchestration using LangGraph
- Four LLM agents plus a deterministic Research Challenger stage
- Persistent researcher memory for beliefs, decisions, methods, and failed experiments
- PDF, TXT, and Markdown document ingestion with validated memory extraction
- React dashboard for browsing, filtering, editing, and deleting research memories
- Semantic memory retrieval using Gemini embeddings with keyword and recency signals
- Retrieval evaluation using Recall@K, MRR@K, and nDCG@K
- Real-time streaming using Server-Sent Events (SSE)
- Structured research report generation
- Research session management and chat history
- MongoDB-based persistent storage
- Downloadable PDF research reports
- Markdown rendering with GitHub Flavored Markdown support
- Intermediate agent output visualization
- Responsive dark-themed user interface
- Docker Compose support

---

## Architecture

```mermaid
flowchart TD
    A[User Query] --> B[React Frontend]
    B --> C[FastAPI Backend]
    C --> D[Planner Agent]
    D --> E[Search Agent]
    E --> F[Writer Agent]
    F --> G[Research Challenger]
    G --> H[Reviewer Agent]
    H --> I[Final Research Report]
    C <--> J[(MongoDB Research Memory)]
    I --> K[PDF Export]
    C -->|SSE Streaming| B
```

### Multi-Agent Workflow

| Agent | Responsibility |
|---|---|
| Planner Agent | Breaks complex queries into structured research tasks |
| Search Agent | Synthesizes information based on the research plan |
| Writer Agent | Generates a comprehensive Markdown research report |
| Research Challenger | Applies deterministic discipline playbooks and retrieves relevant historical memories to raise explainable review questions |
| Reviewer Agent | Reviews the report and preserves the challenge findings in the final output |

The agents communicate through a shared LangGraph state, allowing each agent to access and process the output of previous agents.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| Programming Languages | Python, JavaScript |
| AI Orchestration | LangGraph, LangChain |
| Large Language Model | Google Gemini API |
| Frontend | React.js |
| Backend | FastAPI, Uvicorn |
| Database | MongoDB, Motor |
| Embeddings | Google Gen AI SDK, Gemini Embedding 001 |
| API Communication | REST APIs |
| Real-Time Streaming | Server-Sent Events (SSE) |
| PDF Generation | ReportLab |
| Markdown Rendering | React Markdown, Remark GFM |
| Containerization | Docker, Docker Compose |
| Version Control | Git, GitHub |

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- MongoDB
- Gemini API Key
- Git

Get your Gemini API key from [Google AI Studio](https://aistudio.google.com/).

### Clone the Repository

```bash
git clone https://github.com/dipteshkumar28/ai-multi-agent-research-chatbot.git

cd ai-multi-agent-research-chatbot
```

### Backend Setup

```powershell
cd backend

python -m venv .venv

.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

Create a `.env` file inside the backend directory and configure the required environment variables.

```env
GEMINI_API_KEY=your_gemini_api_key
MONGO_URI=mongodb://localhost:27017
DB_NAME=research_assistant
GEMINI_EMBEDDING_DIMENSIONS=768\nJWT_SECRET_KEY=replace-with-a-random-secret-of-at-least-32-characters\nJWT_ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Start the FastAPI backend:

```powershell
uvicorn main:app --reload --port 8000
```

API documentation:

http://localhost:8000/docs

### Frontend Setup

Open another terminal:

```powershell
cd frontend

npm install

npm start
```

The frontend runs at:

http://localhost:3000

---

## Run Using Docker

Ensure Docker Desktop is installed and running.

Configure the required environment variables in `backend/.env`.

For Docker Compose, use the MongoDB service hostname:

```env
MONGO_URI=mongodb://mongodb:27017
```

From the root directory, run:

```bash
docker compose up --build -d
```

Check running containers:

```bash
docker compose ps
```

Stop the application:

```bash
docker compose down
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/research/stream` | Streams multi-agent research progress |
| GET | `/api/sessions` | Retrieves research sessions |
| GET | `/api/sessions/{id}` | Retrieves a specific session |
| DELETE | `/api/sessions/{id}` | Deletes a research session |
| POST | `/api/export/pdf/{id}` | Exports a research report as PDF |
| POST | `/api/memory` | Creates a structured researcher-memory record |
| GET | `/api/memory/{researcher_id}` | Lists memories for a researcher workspace |
| POST | `/api/memory/search` | Retrieves memories using semantic similarity, keyword overlap, and recency |
| POST | `/api/memory/reindex` | Generates or refreshes embeddings for existing memories |
| POST | `/api/memory/ingest` | Extracts structured memories from an uploaded PDF, TXT, or Markdown file |
| PUT | `/api/memory/item/{memory_id}` | Updates a stored memory |
| DELETE | `/api/memory/item/{memory_id}` | Deletes a stored memory |
| GET | `/api/memory/documents/{researcher_id}` | Lists ingested source documents |
| DELETE | `/api/memory/documents/item/{document_id}` | Deletes a source document and memories extracted from it |

---

## Future Enhancements

- Live web search using Tavily or SerpAPI
- Source citations and external fact verification
- JWT-based authentication
- User-specific research sessions
- Advanced LLM evaluation and observability
- Multi-provider LLM integration
- Cloud deployment on AWS
- Automated CI/CD pipelines

---

## Author

**Diptesh Kumar**

Full Stack AI Engineer

- GitHub: [dipteshkumar28](https://github.com/dipteshkumar28)
- LinkedIn: [Diptesh Kumar](https://linkedin.com/in/diptesh-kumar-3953b32a3)

---

Built to demonstrate practical experience in multi-agent AI systems, LLM orchestration, full-stack development, real-time streaming, and containerized application architecture.

## Research Memory

The Research Memory module preserves structured beliefs, decisions, failed experiments, methodologies, preferences, and observations. Memories can be created manually or extracted from research documents.

### Memory API

Create a memory:

```http
POST /api/memory
Content-Type: application/json
```

```json
{
  "researcher_id": "demo-researcher",
  "memory_type": "failed_experiment",
  "topic": "Momentum strategy",
  "content": "A short evaluation window overstated historical performance.",
  "reasoning": "The strategy was selected after repeated backtesting.",
  "source": "sample_research_notes.pdf",
  "tags": ["momentum", "backtesting", "evaluation-window"]
}
```

List memories:

```http
GET /api/memory/demo-researcher?limit=100
```

Search memories:

```http
POST /api/memory/search
Content-Type: application/json
```

```json
{
  "researcher_id": "demo-researcher",
  "query": "momentum strategy backtesting",
  "top_k": 5
}
```

### Document ingestion and memory management

The React **Research Memory** view supports:

- Uploading PDF, TXT, and Markdown research notes.
- Extracting up to 15 candidate memories per document using the configured Gemini model.
- Reviewing, manually adding, editing, and deleting individual memories.
- Viewing source-document metadata and deleting a source along with the memories extracted from it.
- Filtering memories by type.

Upload endpoint uses multipart form data:

- `researcher_id`: workspace identifier
- `file`: PDF, TXT, or Markdown file

Limits: 10 MB per upload, up to 50 PDF pages, and up to 30,000 extracted text characters. Scanned/image-only PDFs are not OCR'd and will be rejected when no readable text is available. Original file bytes and extracted raw text are not persisted; the application stores source metadata and validated memory records.

Example:

```bash
curl -X POST http://localhost:8000/api/memory/ingest \
  -F "researcher_id=demo-researcher" \
  -F "file=@research-notes.pdf"
```

Extracted memories are model-generated candidates. Review and correct them in the dashboard before relying on them. Duplicate file content is rejected within the same workspace using a SHA-256 hash.


### Semantic memory retrieval

New and document-extracted memories are embedded using Google's `gemini-embedding-001` text embedding model. The application stores 768-dimensional vectors in MongoDB and retrieves up to 250 workspace-scoped candidate memories using a hybrid score:

- 78% semantic cosine similarity
- 17% lexical keyword overlap
- 5% recency prior (180-day half-life)

Memories created before semantic indexing remain available through keyword fallback. If the embedding API is unavailable, new memories are saved as keyword-only records and searches fall back to lexical ranking. Embedding vectors are never returned by the public memory APIs.

Set `GEMINI_EMBEDDING_DIMENSIONS` to `768`, `1536`, or `3072`. The default is `768`. When changing dimensions, use **Index existing** in the Research Memory dashboard to rebuild vectors in batches of up to 100.

The dashboard's **Semantic search** field uses the same retrieval endpoint. It displays the retrieval method and semantic similarity for returned records.

### Evaluate retrieval quality

A small synthetic, labelled benchmark is provided at `backend/evaluation/memory_retrieval_benchmark.json`. Run it from the backend directory with a configured Gemini API key:

```bash
python -m evaluation.evaluate_memory_retrieval --top-k 3
```

The evaluator reports macro Recall@K, MRR@K, and nDCG@K. It measures a small synthetic test set and is useful for regression checks; it is not a claim of production retrieval accuracy. Add domain-specific queries and human-judged relevant memory IDs before using it as a serious quality benchmark.


### Research Challenger

The Research Challenger runs between the Writer and Reviewer stages. It currently provides:

- A point-in-time data / look-ahead review prompt for financial backtests.
- A multiple-testing and strategy-selection review prompt for financial backtests.
- Historical-memory prompts for relevant failed experiments, beliefs, decisions, and methodologies.
- Structured findings containing severity, question, rationale, matched trigger terms, and source information.
- A deterministic Markdown appendix in the final research report.

These playbooks are screening heuristics. A medium-severity finding can mean that a methodology detail was not documented in the supplied text; it does not mean a bias was proven. A human must inspect the underlying datasets, timestamps, and experimental procedure.

Run backend unit tests from the backend directory:

```bash
python -m unittest discover -s tests -v
```

### Security and privacy limitations

The API now requires a signed bearer token for research, memory, document, session, and PDF endpoints. Passwords are hashed using Argon2. Memory and document workspace IDs are namespaced by authenticated user ID, and session/export queries filter by owner. Configure `JWT_SECRET_KEY` with a cryptographically random secret of at least 32 characters. Tokens expire after 60 minutes by default (5–1440 minutes configurable). The frontend stores tokens in tab-scoped `sessionStorage`, which is still exposed to successful XSS; use HTTPS and a strict content-security policy. Legacy records without verified owners are intentionally not automatically assigned to the first account. An explicit trusted ownership migration is required to recover them. This milestone is not yet a full production security certification: add rate limiting, email verification, password recovery, token revocation, audit logging, malware scanning, and monitoring before public deployment. Uploaded documents are sent to the configured Gemini provider for extraction, and memory/query text is sent to Gemini for embeddings when semantic indexing is enabled. Only upload material you are permitted to share with that provider. Use synthetic/demo data during development.
