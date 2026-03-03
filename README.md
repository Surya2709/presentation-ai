# Presentation Generator (Python + SQLite + React)

## Structure
- `backend/`: Flask API, SQLite persistence, MCP stdio tools, E2E tests.
- `frontend/`: React single-page workspace (edit + preview + present).

## Run backend
```bash
cd backend
python3 app.py
```
Backend URL: `http://127.0.0.1:8000`
Token: `Bearer dev-token`

## Run frontend
```bash
cd frontend
python3 dev_server.py
```
Frontend URL: `http://127.0.0.1:5173`

## Run E2E tests
```bash
cd backend
python3 -m unittest -v tests/test_e2e.py
```

## Run MCP demo (intraday trading presentation)
```bash
cd backend
python3 mcp_demo_intraday.py
```

