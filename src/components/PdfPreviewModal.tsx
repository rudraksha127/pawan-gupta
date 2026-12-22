import { useEffect } from "react";
import type { ReportInfo } from "../types";

interface PdfPreviewModalProps {
  report: ReportInfo | null;
  onClose: () => void;
}

export function PdfPreviewModal({ report, onClose }: PdfPreviewModalProps) {
  useEffect(() => {
    if (!report) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [report, onClose]);

  if (!report) return null;

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="preview-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal">
        <div className="modal-header">
          <h3 id="preview-title" className="modal-title">
            {report.title} &mdash; <span className="mono">{report.filename}</span>
          </h3>
          <div className="modal-header-actions">
            <a
              className="btn btn-secondary btn-sm"
              href={report.blob_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open Tab
            </a>
            <a
              className="btn btn-primary btn-sm"
              href={report.blob_url}
              download={report.filename}
            >
              Download
            </a>
            <button
              type="button"
              className="btn-close"
              aria-label="Close preview"
              onClick={onClose}
            >
              &times;
            </button>
          </div>
        </div>
        <div className="modal-body">
          <iframe src={report.blob_url} title={`${report.title} Preview`} />
        </div>
      </div>
    </div>
  );
}
