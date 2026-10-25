AXIOM FRONTEND PATCH

Prerequisites:
- Existing Next.js App Router project in paperpilot-project/frontend
- npm install lucide-react motion
- Existing FastAPI server running at http://127.0.0.1:8000
- CORS middleware in paperpilot/api.py allowing http://localhost:3000

Copy:
- app/page.tsx -> frontend/app/page.tsx
- app/layout.tsx -> frontend/app/layout.tsx
- app/globals.css -> frontend/app/globals.css
- .env.local.example -> frontend/.env.local (unless already configured)

Run from frontend directory:
  npm run dev

Then visit http://localhost:3000

Backend endpoints expected:
GET /papers
POST /papers/upload
DELETE /papers/{paper_id}
POST /ask
GET /papers/{paper_id}/summary
POST /papers/compare

Notes:
- Keep your existing backend, vector DB, and Streamlit backup.
- Paper comparison/summarization may take time due to Gemini calls.
- This patch is designed for local development, not an authenticated public deployment.
