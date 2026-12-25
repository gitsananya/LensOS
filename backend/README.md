# LensOS backend

FastAPI serves the API and RQ runs image processing in a separate worker. PostgreSQL, Redis, Qdrant and a private S3 bucket are required. See the [project README](../README.md) for the container setup and deployment workflow.

## Run without containers

Use Python 3.12 and create a virtual environment outside version control. Install `requirements.txt` with pip. For a CPU installation, install `torch==2.8.0` from the PyTorch CPU wheel index before installing the requirements.

Set the following variables in `backend/.env` or your environment.

| Variable | Example or purpose |
| --- | --- |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | PostgreSQL credentials and database |
| `DB_HOST`, `DB_PORT` | `localhost`, `5432` |
| `REDIS_URL` | `redis://localhost:6379/0` |
| `VECTOR_DB_URL` | `http://localhost:6333` |
| `JWT_SECRET`, `JWT_ALGORITHM` | Long random secret and `HS256` |
| `AWS_REGION`, `AWS_BUCKET_NAME` | Private S3 bucket location |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Optional when using the AWS credential chain |
| `HF_TOKEN` | Hugging Face inference token |
| `CORS_ORIGINS` | Comma separated frontend origins |

From the `backend` directory, run migrations before starting the API.

```bash
python -m app.utils.init_db
uvicorn main:app --reload
```

In a second terminal, start the worker.

```bash
python worker_task.py
```

The API exposes `/health/live` and `/health/ready`. The readiness endpoint checks PostgreSQL, Redis and Qdrant. It does not check external inference or S3 access.

## Checks

```bash
python -m unittest discover -s tests -v
python -m compileall -q app main.py worker_task.py
```

The integration smoke test in `tests/integration_smoke.py` requires a fresh migrated database and running Redis and Qdrant. CI supplies these services and runs the test with `python -m tests.integration_smoke`.
