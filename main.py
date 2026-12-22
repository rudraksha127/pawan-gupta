"""Local entrypoint to run SeatWise server (on Vercel, api/index.py is used)."""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("backend.app:app", host="127.0.0.1", port=8000, reload=False)
