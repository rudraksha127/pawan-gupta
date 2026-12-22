import { useRef, useState } from "react";
import type { ChangeEvent, DragEvent, KeyboardEvent } from "react";
import type { ValidationSummary } from "../types";

interface UploadScreenProps {
  file: File | null;
  summary: ValidationSummary | null;
  loading: boolean;
  error: string | null;
  onFileSelected: (file: File) => void;
  onNext: () => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function UploadScreen({
  file,
  summary,
  loading,
  error,
  onFileSelected,
  onNext,
}: UploadScreenProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const openPicker = () => inputRef.current?.click();

  const handleKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      openPicker();
    }
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) onFileSelected(dropped);
  };

  const handleChange = (e: ChangeEvent<HTMLInputElement>) => {
    const picked = e.target.files?.[0];
    if (picked) onFileSelected(picked);
    e.target.value = "";
  };

  return (
    <section aria-labelledby="upload-title">
      <h2 id="upload-title" className="section-title">
        Upload Excel Workbook
      </h2>
      <p className="section-sub">
        Upload the prepared Excel file with student and classroom details.
      </p>

      <div
        className={`dropzone ${dragOver ? "dragover" : ""}`}
        tabIndex={0}
        role="button"
        aria-label="Drag and drop Excel file or click to browse"
        onClick={openPicker}
        onKeyDown={handleKeyDown}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".xlsx"
          className="visually-hidden"
          onChange={handleChange}
        />
        <svg
          className="dropzone-icon"
          width="48"
          height="48"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          aria-hidden="true"
        >
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <path d="M9 13l6 6" />
          <path d="M15 13l-6 6" />
        </svg>
        <p className="dropzone-title">Drag &amp; drop your Excel file here</p>
        <p className="dropzone-link">or click to browse (.xlsx)</p>
      </div>

      {loading && (
        <div className="loading-line" aria-live="polite">
          <span className="spinner" aria-hidden="true" />
          <span>Reading and validating workbook&hellip;</span>
        </div>
      )}

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {file && summary && !loading && (
        <div className="file-pill">
          <div className="file-pill-left">
            <svg
              width="24"
              height="24"
              viewBox="0 0 24 24"
              fill="none"
              stroke="#16803d"
              strokeWidth="2"
              aria-hidden="true"
            >
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
            </svg>
            <div>
              <div className="file-pill-name">{file.name}</div>
              <div className="file-pill-meta">
                {formatSize(file.size)} &bull; {summary.student_count.toLocaleString()}{" "}
                students &bull; {summary.branch_count} branches &bull;{" "}
                {summary.room_count} rooms
              </div>
            </div>
          </div>
          <span className="check-dot" aria-label="Uploaded successfully">
            &#10003;
          </span>
        </div>
      )}

      {summary && summary.errors.length > 0 && (
        <div className="alert alert-error" role="alert">
          <strong>{summary.errors.length} blocking error(s) found:</strong>{" "}
          {summary.errors[0].message}
        </div>
      )}

      {summary && summary.valid && summary.warnings.length > 0 && (
        <div className="alert alert-warn">
          <strong>{summary.warnings.length} notice(s):</strong>{" "}
          {summary.warnings.map((w) => w.message).join(" • ")}
        </div>
      )}

      <div className="action-bar right-only">
        <button
          type="button"
          className="btn btn-primary"
          disabled={!summary?.valid || loading}
          onClick={onNext}
        >
          Next &rarr;
        </button>
      </div>
    </section>
  );
}
