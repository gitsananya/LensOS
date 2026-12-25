# LensOS

LensOS is a photo library with semantic search. Upload images, let the background worker generate captions and metadata, and find photos using natural language and filters.

## Architecture

The React frontend talks to a FastAPI API. PostgreSQL stores users and asset metadata, S3 stores originals, Redis and RQ schedule processing, and Qdrant stores CLIP embeddings. The worker calls the configured Hugging Face inference provider for captions and scene metadata. Search combines vector similarity with metadata and recency signals.

## Run locally with containers

Requirements are Docker with Compose, a private S3 bucket, AWS access to that bucket, and a Hugging Face token with access to the configured inference model. The first processing job and first search download the CLIP model from Hugging Face.

1. Copy `.env.example` to `.env` if you do not already have one. Fill in the values. Prefer an IAM role where available.
2. Start the services with the commands below from the repository root.

```bash
export LENSOS_IMAGE_PREFIX=lensos-local
export LENSOS_IMAGE_TAG=dev
docker compose -f compose.production.yml -f compose.local.yml up --build -d --wait
```

Open `http://localhost:8080`. The API is available through `/api` on the same origin. Use `docker compose -f compose.production.yml -f compose.local.yml logs -f` to inspect services with the same environment variables exported. Stop with `down`. Named volumes retain database and vector data.

For running without containers, see [backend setup](backend/README.md). Set `VITE_API_BASE_URL` in `frontend/.env.local` if the API is not at `http://127.0.0.1:8000`.

## CI and releases

The **CI and publish** workflow runs on pull requests and pushes to `main`. It checks backend compilation, file validation, database migrations, authentication and readiness against PostgreSQL, Redis and Qdrant. It also runs frontend lint and build checks and builds both container images. Successful pushes to `main` publish images to GitHub Container Registry with `sha-<commit>` tags.

Configure branch protection for `main` to require the backend, frontend and images checks. Enable the GitHub Actions package write permission for publishing. The workflow does not publish images from pull requests.

## Production deployment

The **Deploy production** workflow is manually started from `main` with a published `sha-<40 hexadecimal characters>` tag. Configure the GitHub `production` environment with required reviewers and these secrets before using it.

| Secret | Value |
| --- | --- |
| `DEPLOY_HOST` | SSH hostname of the deployment server |
| `DEPLOY_USER` | Deployment account |
| `SSH_PRIVATE_KEY` | SSH key for that account |
| `SSH_KNOWN_HOSTS` | Verified SSH host key entry |

The server needs Docker Engine, Compose, a private `/opt/lensos` directory writable by the deployment account, and `/opt/lensos/.env` populated from `.env.example` with real values. Configure the server's Docker login for GHCR if the images are private. Place a TLS reverse proxy in front of the loopback HTTP port. Keep credentials in the server environment file or use an AWS role available to the containers.

The workflow verifies the image tags, copies the Compose file and deployment script, runs the migration, and waits for service health. On a failed health check, the script attempts to restore the previous image tag when available. Database migrations are forward only. Back up PostgreSQL, Qdrant and S3 before releasing schema changes and verify rollback compatibility first. The deployment does not provision a server, DNS, TLS or an S3 bucket.

## Operational notes

- Keep PostgreSQL, Redis and Qdrant on the private Compose network. Only the frontend binds a loopback host port.
- The migration job records its revision and serializes migrations with a PostgreSQL advisory lock. Add a new revision for future schema changes.
- A vector dimension mismatch stops startup. Create and populate a new collection explicitly before switching models.
- The worker retries failed jobs. Optional AI metadata can be unavailable while an image remains searchable by its embedding.
- The initial deployment requires real provider credentials and an S3 bucket. Model calls can incur costs.
