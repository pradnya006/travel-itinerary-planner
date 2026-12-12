# VoyageAI — Personalized Travel Itinerary Planner

Full-stack AI-powered travel itinerary planner built with **React (Vite + Tailwind CSS)**, **FastAPI**, **Google Gemini API**, and **Supabase**.

## Project Structure

- `backend/` — FastAPI REST API + Gemini AI itinerary generator & day refiner
- `frontend/` — React SaaS dashboard with Smart Trip Builder, Itinerary Viewer, and Supabase Auth
- `supabase/schema.sql` — PostgreSQL schema & Row-Level Security (RLS) policies
- `render.yaml` — Render deployment blueprint for the FastAPI backend
- `frontend/vercel.json` — Vercel SPA routing configuration for the React frontend

---

## Local Development

### 1. Backend Setup
```powershell
cd backend
copy .env.example .env
# Add your GEMINI_API_KEY and Supabase credentials to .env (optional for local fallback mode)
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend Setup
```powershell
cd frontend
copy .env.example .env
# Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to .env (optional for Guest Mode)
npm.cmd run dev
```

---

## Cloud Deployment (Supabase + Render + Vercel)

### Step 1: Supabase (Database & Auth)
1. Create a new project at [supabase.com](https://supabase.com).
2. Open **SQL Editor** and run the contents of `supabase/schema.sql`.
3. Go to **Project Settings → API** and copy:
   - **Project URL** (`SUPABASE_URL` / `VITE_SUPABASE_URL`)
   - **anon public key** (`SUPABASE_KEY` / `VITE_SUPABASE_ANON_KEY`)

### Step 2: Render (FastAPI Backend)
1. Push this repository to GitHub.
2. On [render.com](https://render.com), click **New → Web Service** (or **Blueprint** to auto-load `render.yaml`).
3. Set **Root Directory** to `backend`, **Build Command** to `pip install -r requirements.txt`, and **Start Command** to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
4. Add Environment Variables:
   - `GEMINI_API_KEY`: Your Google Gemini API key from [aistudio.google.com](https://aistudio.google.com/)
   - `SUPABASE_URL`: Your Supabase Project URL
   - `SUPABASE_KEY`: Your Supabase anon/service_role key
   - `CORS_ORIGINS`: Your Vercel frontend URL (e.g., `https://your-app.vercel.app`)
5. Deploy and copy your Render service URL (e.g., `https://voyageai-backend.onrender.com`).

### Step 3: Vercel (React Frontend)
1. On [vercel.com](https://vercel.com), click **Add New → Project** and import your GitHub repository.
2. Set **Root Directory** to `frontend` and **Framework Preset** to `Vite`.
3. Add Environment Variables:
   - `VITE_API_BASE_URL`: Your Render backend URL (e.g., `https://voyageai-backend.onrender.com`)
   - `VITE_SUPABASE_URL`: Your Supabase Project URL
   - `VITE_SUPABASE_ANON_KEY`: Your Supabase anon public key
4. Deploy!
5. Update `CORS_ORIGINS` on Render with your final Vercel URL if needed.
