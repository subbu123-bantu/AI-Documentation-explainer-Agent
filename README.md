# Doc Agent

A documentation assistant that crawls, indexes, and answers questions from documentation websites, GitHub repos, and PDFs.

## Architecture

```
┌────────────┐    ┌──────────────┐    ┌───────────┐
│  Frontend  │───▶│   Backend    │───▶│  Qdrant   │
│  (React)   │    │  (FastAPI)   │    │ (Vectors) │
└────────────┘    │              │    └───────────┘
                  │              │    ┌───────────┐
                  │              │───▶│ PostgreSQL│
                  │              │    │  (Data)   │
                  │              │    └───────────┘
                  │              │    ┌───────────┐
                  │              │───▶│ SeaweedFS │
                  │              │    │  (Files)  │
                  └──────────────┘    └───────────┘
```

### Components

| Service | Role |
|---|---|
| **Backend** (FastAPI) | API server, crawling, chunking, embedding, RAG query |
| **Frontend** (React + Vite) | UI for crawl, browse, and ask |
| **PostgreSQL** (pgvector) | Document metadata, users, text chunks |
| **Qdrant** | Vector storage for semantic search |
| **SeaweedFS** | File storage for uploaded PDFs |
| **Groq** (LLM) | Answer generation from retrieved context |

### Project Structure

```
backend/
├── api/                    # Route handlers (thin endpoints)
│   ├── ask.py              #  POST /ask, /search
│   ├── auth.py             #  POST /auth/register, /login, /refresh
│   └── crawl.py            #  POST /crawl, /crawl/github, /crawl/pdf
├── crawler/                # Crawler implementations
│   ├── runner.py           #   Web crawler (crawl4ai)
│   ├── github.py           #   GitHub repo crawler
│   ├── pdf.py              #   PDF download, upload, extraction
│   └── filter_service.py   #   LLM-based page relevance filter
├── database/
│   ├── session.py          #   SQLAlchemy engine, session, init_db()
│   ├── migration.py        #   Schema migrations
│   └── models/
│       ├── document.py     #   Document model
│       └── user.py         #   User model
├── services/
│   ├── embedding_service.py    #    Document → chunks → embeddings
│   ├── qdrant_service.py       #    Vector upsert/search
│   ├── search_service.py       #    RAG search pipeline
│   ├── llm_service.py          #    LLM answer generation
│   ├── chunking_service.py     #    Text → semantic chunks
│   ├── storage_service.py      #    SeaweedFS file upload
│   ├── document_service.py     #    Document CRUD
│   ├── github_service.py       #    GitHub crawl orchestration
│   ├── crawler_service.py      #    LLM-based URL discovery
│   └── reranker.py
├── auth/
│   └── jwt.py              #   JWT token helpers
├── embedding/
│   └── embedding.py        #   Sentence-transformers model
├── parser/
│   └── markdown_parser.py
└── tests/
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- A [Groq API key](https://console.groq.com)

### Setup

```bash
# 1. Clone and enter the project
git clone <repo-url> && cd doc-agent

# 2. Set your Groq API key in .env
GROQ_API_KEY=gsk_your_key_here

# 3. Start all services
docker compose up -d --build

# 4. Start the frontend (separate terminal)
cd frontend && npm install && npm run dev
```

Open **http://localhost:5173** — register an account, then start crawling.

### nginx upload size limit

If the app is served behind an nginx reverse proxy, nginx rejects uploads larger than its
`client_max_body_size` (default **1MB**) with a `413 Request Entity Too Large` error **before**
the backend sees them. A ready-made config is in `deploy/nginx/nginx.conf`:

```bash
# host deploy
sudo cp deploy/nginx/nginx.conf /etc/nginx/nginx.conf
sudo nginx -t && sudo systemctl reload nginx
```

`client_max_body_size` must be at least `MAX_UPLOAD_SIZE_MB` (backend default `25`). Oversized
uploads that do reach the backend now return a clean JSON `413` from `POST /crawl/pdf/upload`
instead of an nginx error page.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `GROQ_API_KEY` | — | Groq API key for LLM |
| `DATABASE_URL` | `postgresql://postgres:postgres@localhost:5432/docagent` | PostgreSQL connection string |
| `QDRANT_HOST` | `qdrant` | Qdrant hostname |
| `SEAWEEDFS_FILER_URL` | `http://seaweedfs_filer:8888` | SeaweedFS Filer URL |
| `JWT_SECRET_KEY` | `change-me-in-production` | JWT signing secret |
| `MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |
| `MAX_UPLOAD_SIZE_MB` | `25` | Max PDF upload size (MB) for `POST /crawl/pdf/upload` |
| `LANGSMITH_API_KEY` | — | LangSmith tracing (optional) |

## API Endpoints

### Auth
| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Register a new user |
| POST | `/auth/login` | Login, returns JWT tokens |
| POST | `/auth/refresh` | Refresh access token |

### Crawl
| Method | Path | Description |
|---|---|---|
| POST | `/crawl` | Crawl a documentation website |
| GET | `/crawl/stream` | SSE stream for website crawl |
| POST | `/crawl/github` | Crawl a GitHub repo |
| GET | `/crawl/github/stream` | SSE stream for GitHub crawl |
| POST | `/crawl/pdf` | Crawl a PDF from URL |
| GET | `/crawl/pdf/stream` | SSE stream for PDF crawl |
| POST | `/crawl/pdf/upload` | Upload a PDF file |

### Ask
| Method | Path | Description |
|---|---|---|
| POST | `/ask` | Ask a question (RAG query) |
| POST | `/search` | Search indexed docs (no LLM) |

### Documents
| Method | Path | Description |
|---|---|---|
| GET | `/documents` | List indexed documents |
| GET | `/documents/:id` | Get document detail |

## Pipeline

```
Crawl URL/PDF/Repo
    │
    ▼
Extract text (markdown / PDF parsing)
    │
    ▼
Filter relevance (LLM gate)
    │
    ▼
Chunk text into sections (heading-aware, 1500-token chunks)
    │
    ▼
Generate embeddings (sentence-transformers, 384-dim)
    │
    ▼
Store in Qdrant (vector DB, cosine similarity)
    │
    ▼
[When user asks a question]
    │
    ▼
Embed query → Qdrant similarity search (top 10)
    │
    ▼
Rerank results (cross-encoder) → top 3
    │
    ▼
LLM generates answer with source citations
```
