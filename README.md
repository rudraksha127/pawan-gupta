# SeatWise — Examination Seating Plan & PDF Generator

A clean, stateless, Vercel-ready web application built with **React + TypeScript (Vite)** and **FastAPI + ReportLab (Python Serverless)**.

## Folder Structure

```text
├── api/
│   └── index.py              # Vercel Python serverless entrypoint (exports FastAPI `app`)
├── backend/
│   ├── app.py                # Stateless FastAPI routes (/api/validate, /api/generate, /api/template)
│   ├── models.py             # Pydantic schemas
│   ├── enrollment.py         # Natural sorting & consecutive range compaction
│   ├── excel_reader.py       # openpyxl reader & artifact normalization
│   ├── validator.py          # Validation rules (duplicates, missing fields, capacities)
│   ├── allocator.py          # Deterministic sequential + checkerboard parity engine
│   ├── pdf_generator.py      # Pure-Python ReportLab PDF generator (zero Chrome/GTK needed)
│   └── template_builder.py   # Downloadable .xlsx template builder
├── src/                      # React + TypeScript frontend
│   ├── components/
│   │   ├── UploadScreen.tsx
│   │   ├── ValidationScreen.tsx
│   │   ├── ReportsScreen.tsx
│   │   └── PdfPreviewModal.tsx
│   ├── App.tsx
│   ├── main.tsx
│   ├── styles.css
│   └── types.ts
├── tests/                    # Automated pytest suite
├── index.html                # Vite entry
├── package.json
├── tsconfig.json
├── vite.config.ts
├── vercel.json               # Vercel build & serverless routing
├── requirements.txt          # Python serverless dependencies
└── main.py                   # Local dev server entrypoint
```

## Deploy on Vercel

1. Push this repository to GitHub / GitLab / Bitbucket.
2. Import the project in **Vercel**.
3. Vercel automatically detects `vercel.json`:
   - Builds the React + TypeScript app (`npm run build` → `dist/`)
   - Deploys `api/index.py` as a Python Serverless Function for `/api/*` and `/health`
   - Serves the SPA from `dist/index.html`
4. No environment variables, database, Redis, or headless browser setup required.

## Local Development

```powershell
# Install dependencies
pip install -r requirements.txt pytest httpx
npm install

# Build frontend & run server
npm run build
python main.py
```

Open `http://127.0.0.1:8000` in your browser.

For hot-reload development, run `python main.py` in one terminal and `npm run dev` in another (Vite proxies `/api` to port `8000`).

## Run Tests

```powershell
pytest -v
```
