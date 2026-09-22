# LensOS
# LensOS

**LensOS is an AI-powered semantic image management system.** Instead of digging through folders, filenames, or manually-typed tags, you upload photos and find them again by describing what's in them — "dog on the beach in the afternoon," "receipts from March," "friends smiling" — and LensOS understands the *meaning* of that query, not just the words in it.

If you're landing on this repo for the first time: this isn't a single fixed design. It's the product of four iterative rebuilds, each one solving a concrete problem the previous version ran into. That history is worth knowing because it explains *why* the system looks the way it does — so this README walks through it rather than just listing the final feature set.

## Why this exists

Traditional photo libraries index images by filename, folder, or manually-assigned tags. That breaks down fast:

- Tagging thousands of photos by hand doesn't scale.
- Keyword search only works if your search term happens to match the exact word someone used in the metadata — a photo tagged "vacation" never surfaces for a search like "beach at sunset."
- People remember photos by what's *in* them, not by what they were named.

LensOS closes that gap using vision-language AI and vector embeddings: every upload is automatically captioned, tagged, and converted into a mathematical representation of its meaning, so a natural-language search can find it by similarity rather than exact match.

## How it evolved (V1 → V4)

### V1 — Caption-based semantic search
The first working version kept things simple and synchronous. On upload, a Hugging Face vision-language model generated a caption and a list of tags for the image ("a person holding a luxury perfume bottle" → `["perfume", "fragrance", "luxury", "bottle", "fashion"]`). That text was combined and passed through a text embedding model (**BGE-small**, 384 dimensions) to produce a vector, stored in **Qdrant**. A search query went through the same embedding model, and the closest vectors (by cosine similarity) were returned.

This proved the concept end-to-end — upload → AI annotation → embedding → vector search — but it had real limitations:
- Retrieval quality was only as good as the caption. If the model missed an object or oversimplified the scene, the embedding couldn't represent it.
- Turning an image into text first and *then* into a vector throws away visual detail — spatial relationships, colors, composition — that words don't capture well.
- Everything happened inside a single HTTP request, so uploads were slow and blocked on external AI calls.

### V2 — Direct visual embeddings (CLIP)
To stop losing information at the caption stage, V2 replaced the caption→embedding pipeline with **CLIP** (`openai/clip-vit-base-patch32`), which embeds the image itself — not a text description of it — directly into a 512-dimensional vector space that text queries can also be mapped into. This removed the caption as a bottleneck for search accuracy; captions and tags were kept only as metadata for the UI, not for indexing.

Result: noticeably better retrieval for queries involving specific objects, scenes, or actions that a caption might have glossed over. But the pipeline was still synchronous — every upload still waited on CLIP inference before returning.

### V3 — Asynchronous processing
V3 didn't touch retrieval quality at all — it fixed *responsiveness*. Uploads now return almost immediately: the file is validated and pushed to S3, an asset row is created with status `pending`, and a background job is queued (via **Redis Queue / RQ**). A separate worker process picks up the job, runs CLIP inference, generates the embedding, writes it to Qdrant, and updates the asset status to `ready` (or `failed`, after retrying up to 3 times).

This decoupled AI processing from the request/response cycle entirely — upload latency dropped from roughly 1–2 seconds to ~100–200ms, and the system could absorb concurrent uploads without blocking. The trade-off: assets pass through a brief `pending` → `processing` window before they're searchable.

### V4 — Hybrid retrieval and an intelligence layer
Pure embedding similarity has a ceiling: a query like "dog on the beach during afternoon" bundles three separate constraints (object, scene, time) into one vector, and a single similarity score can't cleanly represent "match all of these." V4 addresses this by extracting structured metadata for every image — **detected objects, scene classification, time-of-day, and indoor/outdoor environment** — alongside the existing CLIP embedding.

Search became **hybrid and two-staged**:
1. The query is embedded and Qdrant returns the top semantically similar candidates.
2. Those candidates are filtered/re-scored against structured metadata (objects, scenes, environment, time-of-day, tags).

Results are ranked using a weighted composite score, not similarity alone:

```
final_score = semantic_similarity
            + metadata_match_boost
            + recency_boost
            + exact_keyword_boost
```

V4 also added an **intelligence endpoint** (inspect the full extracted metadata behind any asset) and a **reprocess endpoint** (re-run the whole pipeline on an existing asset, useful after model improvements without re-uploading).

## Features (as of V4)

-  **Per-user, JWT-authenticated libraries** — every user's assets and search index are isolated.
-  **Async, non-blocking uploads** — heavy AI work happens on background workers, not the request path.
-  **Automatic captioning & tagging** — no manual metadata entry.
-  **Cinematic metadata extraction** — objects, scene, time-of-day, indoor/outdoor, extracted per image.
-  **Hybrid search** — combine a natural-language query with structured filters (objects, scenes, environment, time-of-day, tags).
-  **Multi-factor ranking** — semantic similarity + metadata match + recency + keyword boosts, not just raw vector distance.
-  **Reprocessing** — re-run the pipeline on an asset without re-uploading.
-  **Secure storage** — originals live in S3, never exposed directly; served via short-lived presigned URLs.
-  **Status tracking** — poll an asset through `pending → processing → ready/failed`.

## Example: hybrid search

Request:
```json
{
  "query": "dog on the beach",
  "tags": ["dog"],
  "objects": ["dog"],
  "scenes": ["beach"],
  "environment": "outdoor",
  "time_of_day": ["afternoon"]
}
```

Response (trimmed):
```json
{
  "results": [
    {
      "id": 12,
      "caption": "dog running on beach",
      "detected_objects": ["dog", "sand"],
      "scene_label": "beach",
      "time_label": "afternoon",
      "environment_label": "outdoor",
      "semantic_similarity": 0.73,
      "metadata_match_boost": 1.0,
      "recency_boost": 1.0,
      "exact_keyword_boost": 0.67,
      "final_score": 0.79
    }
  ]
}
```

## Architecture

The backend is layered — Router → Service → Repository → Database — so that HTTP handling, business logic, persistence, and storage stay independent of each other. This is what made it possible to swap the embedding strategy (V1→V2) and bolt on an entire async pipeline (V2→V3) without rewriting the API surface.

```
┌────────────┐     REST/JSON      ┌─────────────┐
│  React SPA │ ─────────────────▶ │  FastAPI    │
│  (Vite)    │ ◀───────────────── │  API server │
└────────────┘   presigned URLs   └──────┬──────┘
                                          │
                        ┌─────────────────┼─────────────────┐
                        ▼                 ▼                 ▼
                 ┌─────────────┐  ┌───────────────┐  ┌─────────────┐
                 │ PostgreSQL  │  │  Amazon S3     │  │ Redis / RQ  │
                 │ (metadata)  │  │  (originals)   │  │ (job queue) │
                 └─────────────┘  └───────────────┘  └──────┬──────┘
                                                              ▼
                                                     ┌──────────────────┐
                                                     │  Worker process   │
                                                     │  CLIP embedding + │
                                                     │  cinematic tags   │
                                                     └────────┬─────────┘
                                                              ▼
                                                       ┌─────────────┐
                                                       │   Qdrant    │
                                                       │ (vectors)   │
                                                       └─────────────┘
```

**Worker pipeline per asset:**
1. Download image from S3 via the stored file key.
2. Generate a 512-dimensional CLIP embedding.
3. Run object detection, scene classification, time-of-day classification, environment classification.
4. Store the embedding in Qdrant.
5. Store metadata (captions, tags, cinematic labels) in PostgreSQL.
6. Mark the asset `ready` — or `failed` after 3 retry attempts.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite, React Router, Tailwind CSS, Axios |
| Backend API | FastAPI, SQLAlchemy, Pydantic |
| Background jobs | Redis + RQ |
| Relational storage | PostgreSQL |
| Object storage | Amazon S3 |
| Vector storage | Qdrant (HNSW indexing, cosine similarity) |
| AI / ML | CLIP (`openai/clip-vit-base-patch32`) for image/text embeddings, a vision-language pipeline for captions/tags/cinematic metadata, BGE-small (earlier version), PyTorch, Hugging Face Transformers |
| Auth | JWT (PyJWT), bcrypt |

## Project structure

```
LensOS/
├── backend/
│   ├── app/
│   │   ├── core/          # DB session, vector DB client, security
│   │   ├── db/            # SQLAlchemy models, repositories, Pydantic schemas
│   │   ├── routers/        # /auth and /asset API routes
│   │   ├── service/        # business logic: assets, captioning, CLIP, ranking, storage
│   │   └── utils/          # validation, DB/vector init, route protection
│   ├── main.py             # FastAPI app entrypoint
│   ├── worker_task.py      # RQ worker entrypoint
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
└── report_v2.tex           # Full project report / dissertation (LaTeX)
```

## Getting started

### Prerequisites
- Python 3.11+
- Node.js 18+
- PostgreSQL
- Redis
- Qdrant
- An AWS S3 bucket

### Backend

```bash
cd backend
pip install -r requirements.txt
```

Create `backend/.env`:

```
DB_USER=
DB_PASSWORD=
DB_HOST=
DB_PORT=
DB_NAME=
JWT_SECRET=
JWT_ALGORITHM=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_REGION=
AWS_BUCKET_NAME=
HF_TOKEN=
VECTOR_DB_URL=
REDIS_URL=redis://localhost:6379/0
RQ_QUEUE_NAME=asset-processing
RQ_RETRY_MAX=3
RQ_RETRY_INTERVAL=30
RQ_JOB_TIMEOUT=900
```

Run the API:
```bash
uvicorn main:app --reload
```

Run the background worker (separate terminal):
```bash
python worker_task.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Runs on `http://localhost:5173` by default, matching the backend's configured CORS origin.

## API overview

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/signup` | Create a new user |
| POST | `/auth/login` | Log in and receive a JWT |
| POST | `/asset/upload` | Upload an image for processing |
| GET | `/asset` | List the current user's assets |
| GET | `/asset/{id}/status` | Check an asset's processing status |
| DELETE | `/asset/delete/{id}` | Delete an asset |
| POST | `/asset/search` | Semantic search by natural-language query |
| POST | `/asset/search/hybrid` | Hybrid search — query + structured filters, multi-factor ranking |
| GET | `/asset/filters` | Get available filter values for the current user |
| GET | `/asset/intelligence/{id}` | View generated captions/tags/cinematic metadata for an asset |
| PATCH | `/asset/reprocess/{id}` | Re-run the full AI pipeline on an asset |

## Performance, at a glance

| Version | Upload latency | Search latency | What changed |
|---|---|---|---|
| V1 | ~2–3s | ~150–300ms | Caption → text embedding (BGE-small, 384-d) |
| V2 | ~1–2s | ~200–250ms | Direct CLIP image embedding (512-d), no caption dependency |
| V3 | ~100–200ms | ~200–250ms | Upload decoupled from AI processing via Redis Queue |
| V4 | ~100–200ms | ~200–250ms + filtering | Cinematic metadata + hybrid search + ranking engine |

*(Figures are from local evaluation in the project's dissertation report, not guaranteed benchmarks.)*

## Known limitations

- Still depends on externally-hosted inference (Hugging Face / CLIP), which introduces latency variability and an availability dependency.
- Runs a single worker process currently — horizontally scalable by design, but not yet scaled out.
- Ranking weights are fixed rather than personalized or learned from user behavior.
- Evaluated primarily on a personal-scale dataset, not yet stress-tested at very large collection sizes.

## Roadmap

- Self-hosted / GPU inference to reduce external dependency
- Learning-to-rank / personalized ranking based on user interaction
- Distributed worker pools and dynamic scaling
- Duplicate detection, album recommendations
- Multilingual search
- Video and mobile support

## License

No license has been specified yet. Add one (e.g. MIT) if you intend for others to use or contribute to this project.
