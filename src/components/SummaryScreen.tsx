import type { AllocateResponse } from "../types";

interface SummaryScreenProps {
  allocation: AllocateResponse;
  loading: boolean;
  error: string | null;
  onBack: () => void;
  onGenerateReports: () => void;
}

export function SummaryScreen({
  allocation,
  loading,
  error,
  onBack,
  onGenerateReports,
}: SummaryScreenProps) {
  return (
    <section aria-labelledby="summary-title">
      <h2 id="summary-title" className="section-title">
        Allocation Summary
      </h2>
      <p className="section-sub">
        Student and room details after{" "}
        {allocation.occupancy === 2 ? "Double Occupancy (2/desk)" : "Single Occupancy (1/desk)"}{" "}
        processing (seed: <span className="mono">{allocation.seed}</span>).
      </p>

      <div className="kpi-strip">
        <div className="kpi-box">
          <strong>{allocation.total_students.toLocaleString()}</strong>
          <span>Total Students</span>
        </div>
        <div className="kpi-box">
          <strong>{allocation.branch_count}</strong>
          <span>Branches</span>
        </div>
        <div className="kpi-box">
          <strong>{allocation.active_rooms}</strong>
          <span>Active Rooms</span>
        </div>
        <div className="kpi-box">
          <strong>{allocation.total_capacity.toLocaleString()}</strong>
          <span>Total Capacity</span>
        </div>
        <div className="kpi-box status-ok">
          <strong>{allocation.capacity_status}</strong>
          <span>Capacity Status</span>
        </div>
      </div>

      <div className="summary-split">
        <div className="sub-panel">
          <div className="sub-panel-head">Branch-wise Distribution</div>
          <table className="data-table">
            <thead>
              <tr>
                <th>Branch</th>
                <th className="num">Students</th>
                <th className="num">Rooms</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {allocation.branch_distribution.map((row) => (
                <tr key={row.branch}>
                  <td>
                    <strong className="mono">{row.branch}</strong>
                  </td>
                  <td className="num mono">{row.students.toLocaleString()}</td>
                  <td className="num mono">{row.rooms}</td>
                  <td>
                    <span className="status-ok-pill">&#10003; {row.status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td>Total</td>
                <td className="num mono">{allocation.total_students.toLocaleString()}</td>
                <td className="num mono">{allocation.active_rooms}</td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>

        <div className="sub-panel">
          <div className="sub-panel-head">Details &amp; Verification</div>
          <ul className="check-list">
            {allocation.verification_checks.map((chk) => (
              <li key={chk.label}>
                <span className="check-dot" aria-hidden="true">
                  &#10003;
                </span>
                <span>{chk.label}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {loading && (
        <div className="loading-line" aria-live="polite">
          <span className="spinner" aria-hidden="true" />
          <span>Generating Room Chart, Room Summary, Board Summary &amp; ZIP&hellip;</span>
        </div>
      )}

      <div className="action-bar">
        <button type="button" className="btn btn-secondary" onClick={onBack}>
          &larr; Back
        </button>
        <button
          type="button"
          className="btn btn-primary"
          disabled={loading}
          onClick={onGenerateReports}
        >
          Generate Reports &rarr;
        </button>
      </div>
    </section>
  );
}
