interface HomeScreenProps {
  onStart: () => void;
}

export function HomeScreen({ onStart }: HomeScreenProps) {
  return (
    <section className="landing-card" aria-labelledby="home-title">
      <div className="landing-logo-row">
        <svg
          width="48"
          height="48"
          viewBox="0 0 24 24"
          fill="none"
          stroke="#1d5ed7"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M5 10V6a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v4" />
          <path d="M4 10h16v4H4z" />
          <path d="M6 14v6" />
          <path d="M18 14v6" />
        </svg>
        <h1 id="home-title" className="landing-brand">
          SeatWise
        </h1>
      </div>

      <p className="landing-subtitle">Examination Seating Plan Generator</p>
      <p className="landing-desc">
        Upload student and classroom details to automatically create branch-wise alternate
        seating arrangements and downloadable PDF reports.
      </p>

      <div className="feature-grid">
        <article className="feature-card">
          <div className="feature-icon green" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <path d="M9 13l6 6" />
              <path d="M15 13l-6 6" />
            </svg>
          </div>
          <h3>Upload Excel</h3>
          <p>Student &amp; Room Details</p>
        </article>

        <article className="feature-card">
          <div className="feature-icon blue" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
              <circle cx="9" cy="7" r="4" />
              <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
              <path d="M16 3.13a4 4 0 0 1 0 7.75" />
            </svg>
          </div>
          <h3>Auto Allocation</h3>
          <p>Alternate Branch Seating</p>
        </article>

        <article className="feature-card">
          <div className="feature-icon blue" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <line x1="8" y1="13" x2="16" y2="13" />
              <line x1="8" y1="17" x2="14" y2="17" />
            </svg>
          </div>
          <h3>Generate Reports</h3>
          <p>Room, Summary &amp; Board</p>
        </article>
      </div>

      <button type="button" className="btn btn-primary btn-lg" onClick={onStart}>
        Generate Seating Plan &rarr;
      </button>
    </section>
  );
}
