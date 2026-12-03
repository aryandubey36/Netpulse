# Project Architecture & Coding Standards

## Stack
- Backend: Python FastAPI at the repository root (`app/`), running at `http://localhost:8000`.
- Frontend: React + Vite in `/frontend`, running at `http://localhost:5173`.

## Frontend Conventions
- Keep HTTP calls centralized in `frontend/src/api/` and use `import.meta.env.VITE_API_BASE_URL`.
- Match request and response payloads to the Pydantic models in `app/models.py` and routes in `app/routes/`.
- Use functional components, React hooks, and explicit loading and error states for API calls.
- Never hardcode the backend URL inside UI components.
- Never commit `.env` files; update `.env.example` when adding environment variables.
- Do not invent API operations. The current API supports device registration, listing, status updates, health, and alerts; it does not support deletion.

## Contract-First Workflow
Attach `#file:app/models.py` and `#file:app/routes/devices.py` when asking Copilot to change API integration. Keep API client functions and UI changes aligned with the OpenAPI contract at `http://localhost:8000/openapi.json`.