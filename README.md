# ANACIM Dashboard Backend

FastAPI service for indexing ANACIM forecast releases, serving forecast artifacts, and sending live refresh events to the dashboard.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

API docs are available at `http://127.0.0.1:8010/docs`.

## Configuration

```powershell
$env:ANACIM_OUTPUT_ROOT="C:\path\to\forecast\releases"
$env:ANACIM_WEBHOOK_TOKEN="optional-shared-token"
$env:ANACIM_CORS_ORIGINS="http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
```

If `ANACIM_OUTPUT_ROOT` is not set, the backend reads `data/releases`.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```
