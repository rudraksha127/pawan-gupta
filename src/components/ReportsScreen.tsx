import type { GenerateState, ReportInfo } from "../types";

interface ReportsScreenProps {
  data: GenerateState;
  onPreview: (report: ReportInfo) => void;
  onStartNew: () => void;
}

function formatBytes(bytes: number): string {
  if (!bytes) return "0 KB";
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ReportsScreen({ data, onPreview, onStartNew }: ReportsScreenProps) {
  return (
    <section aria-labelledby="reports-heading">
      <div className="success-head">
        <div className="success-badge" aria-hidden="true">
          &#10003;
        </div>
        <div>
          <h2 id="reports-heading" className="section-title" style={{ marginBottom: 0 }}>
            Reports Generated Successfully
          </h2>
          <p className="section-sub" style={{ marginBottom: 0 }}>
            All seating reports are ready to preview and download ({data.reconciliation.input_count.toLocaleString()} students reconciled).
          </p>
        </div>
      </div>

      <div className="reports-grid">
        {data.reports.map((rep) => (
          <article key={rep.key} className="report-card">
            <div className="report-card-top">
              <div className="pdf-icon" aria-hidden="true">
                PDF
              </div>
              <div>
                <h3>{rep.title}</h3>
                <p>
                  {rep.description} ({rep.pages} page{rep.pages === 1 ? "" : "s"})
                </p>
              </div>
            </div>
            <div className="report-actions">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => onPreview(rep)}
              >
                Preview
              </button>
              <a
                className="btn btn-primary btn-sm"
                href={rep.blob_url}
                download={rep.filename}
              >
                Download
              </a>
            </div>
          </article>
        ))}
      </div>

      <div className="zip-bar">
        <div className="zip-left">
          <div className="zip-icon" aria-hidden="true">
            ZIP
          </div>
          <div>
            <strong>Download All (ZIP)</strong>
            <div style={{ fontSize: "12.5px", color: "var(--muted)" }}>
              All 3 reports in a single file &bull; {formatBytes(data.zip_size_bytes)}
            </div>
          </div>
        </div>
        <a
          className="btn btn-primary"
          href={data.zip_blob_url}
          download={data.zip_filename}
        >
          Download All
        </a>
      </div>

      <div className="action-bar right-only">
        <button type="button" className="btn btn-secondary" onClick={onStartNew}>
          Start New Seating Plan
        </button>
      </div>
    </section>
  );
}
