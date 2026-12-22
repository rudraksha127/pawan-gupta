import { useEffect, useRef, useState } from "react";
import { ConfigureScreen } from "./components/ConfigureScreen";
import { HomeScreen } from "./components/HomeScreen";
import { PdfPreviewModal } from "./components/PdfPreviewModal";
import { ReportsScreen } from "./components/ReportsScreen";
import { SummaryScreen } from "./components/SummaryScreen";
import { UploadScreen } from "./components/UploadScreen";
import type {
  AllocateResponse,
  EditableRoom,
  ExamDetails,
  GenerateApiResponse,
  GenerateState,
  OccupancyMode,
  ReportInfo,
  ValidateResponse,
  ValidationSummary,
} from "./types";

type Screen = 0 | 1 | 2 | 3 | 4; // 0=Home, 1=Upload, 2=Configure, 3=Allocate, 4=Download

const EMPTY_EXAM: ExamDetails = {
  institution_name: "",
  institution_code: "",
  examination_title: "",
  examination_date: "",
  course_and_semester: "",
  subject_code: "",
};

function base64ToBlobUrl(base64: string, mime: string): string {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return URL.createObjectURL(new Blob([bytes], { type: mime }));
}

export function App() {
  const [screen, setScreen] = useState<Screen>(0);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [summary, setSummary] = useState<ValidationSummary | null>(null);
  const [occupancy, setOccupancy] = useState<OccupancyMode>(1);
  const [seed, setSeed] = useState<number>(2026);
  const [examDetails, setExamDetails] = useState<ExamDetails>(EMPTY_EXAM);
  const [rooms, setRooms] = useState<EditableRoom[]>([]);
  const [allocation, setAllocation] = useState<AllocateResponse | null>(null);
  const [reportData, setReportData] = useState<GenerateState | null>(null);

  const blobUrlsRef = useRef<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [allocating, setAllocating] = useState(false);
  const [allocError, setAllocError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [genError, setGenError] = useState<string | null>(null);
  const [previewReport, setPreviewReport] = useState<ReportInfo | null>(null);

  const revokeUrls = () => {
    blobUrlsRef.current.forEach((u) => URL.revokeObjectURL(u));
    blobUrlsRef.current = [];
  };

  useEffect(() => revokeUrls, []);

  const handleFileSelected = async (file: File) => {
    setUploadError(null);
    if (!file.name.toLowerCase().endsWith(".xlsx")) {
      setUploadError("Please select a valid .xlsx Excel workbook.");
      return;
    }
    const fd = new FormData();
    fd.append("file", file);
    setUploading(true);
    try {
      const res = await fetch("/api/validate", { method: "POST", body: fd });
      const data = (await res.json()) as ValidateResponse & { error?: string };
      if (!res.ok) {
        setUploadError(data.error || "Could not read workbook.");
        return;
      }
      revokeUrls();
      setUploadedFile(file);
      setSummary(data.summary);
      setExamDetails(data.summary.exam_details || EMPTY_EXAM);
      setRooms(
        data.summary.rooms.map((r, i) => ({
          id: `r-${i}-${r.room_no}`,
          selected: true,
          room_no: r.room_no,
          rows: r.rows,
          columns: r.columns,
          seats_per_column: r.is_irregular ? r.seats_per_column.join(", ") : "",
          block: r.block,
          floor: r.floor,
          invigilator_1: r.invigilator_1,
          invigilator_2: r.invigilator_2,
        })),
      );
      setAllocation(null);
      setReportData(null);
      setAllocError(null);
      setGenError(null);
    } catch {
      setUploadError("Network error while uploading the file.");
    } finally {
      setUploading(false);
    }
  };

  const buildFormData = () => {
    const fd = new FormData();
    if (uploadedFile) fd.append("file", uploadedFile);
    fd.append("occupancy", String(occupancy));
    fd.append("seed", String(seed));
    const chosenRooms = rooms
      .filter((r) => r.selected)
      .map((r) => ({
        room_no: r.room_no.trim(),
        rows: r.rows,
        columns: r.columns,
        seats_per_column: r.seats_per_column.trim(),
        block: r.block.trim(),
        floor: r.floor.trim(),
        invigilator_1: r.invigilator_1.trim(),
        invigilator_2: r.invigilator_2.trim(),
      }));
    fd.append("rooms_override", JSON.stringify(chosenRooms));
    fd.append("exam_details_override", JSON.stringify(examDetails));
    return fd;
  };

  const handleAllocate = async () => {
    if (!uploadedFile || !summary?.valid) return;
    setAllocError(null);
    setAllocating(true);
    try {
      const res = await fetch("/api/allocate", { method: "POST", body: buildFormData() });
      const data = (await res.json()) as AllocateResponse & { error?: string };
      if (!res.ok) {
        setAllocError(data.error || "Allocation failed.");
        return;
      }
      setAllocation(data);
      setReportData(null);
      setScreen(3);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch {
      setAllocError("Network error while running allocation.");
    } finally {
      setAllocating(false);
    }
  };

  const handleGenerateReports = async () => {
    if (!uploadedFile || !allocation) return;
    setGenError(null);
    setGenerating(true);
    try {
      const res = await fetch("/api/generate", { method: "POST", body: buildFormData() });
      const data = (await res.json()) as GenerateApiResponse & { error?: string };
      if (!res.ok) {
        setGenError(data.error || "Report generation failed.");
        return;
      }
      revokeUrls();
      const hydrated: ReportInfo[] = data.reports.map((rep) => {
        const blobUrl = base64ToBlobUrl(rep.content_base64, "application/pdf");
        blobUrlsRef.current.push(blobUrl);
        return { ...rep, blob_url: blobUrl };
      });
      const zipUrl = base64ToBlobUrl(data.zip_base64, "application/zip");
      blobUrlsRef.current.push(zipUrl);

      setReportData({
        status: data.status,
        occupancy: data.occupancy,
        seed: data.seed,
        reconciled: data.reconciled,
        reconciliation: data.reconciliation,
        reports: hydrated,
        zip_filename: data.zip_filename,
        zip_size_bytes: data.zip_size_bytes,
        zip_blob_url: zipUrl,
      });
      setScreen(4);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch {
      setGenError("Network error while generating reports.");
    } finally {
      setGenerating(false);
    }
  };

  const handleReset = () => {
    revokeUrls();
    setUploadedFile(null);
    setSummary(null);
    setAllocation(null);
    setReportData(null);
    setExamDetails(EMPTY_EXAM);
    setRooms([]);
    setUploadError(null);
    setAllocError(null);
    setGenError(null);
    setPreviewReport(null);
    setScreen(1);
  };

  const steps: { id: 1 | 2 | 3 | 4; label: string; enabled: boolean }[] = [
    { id: 1, label: "Upload", enabled: true },
    { id: 2, label: "Configure", enabled: Boolean(summary?.valid) },
    { id: 3, label: "Allocate", enabled: Boolean(allocation) },
    { id: 4, label: "Download", enabled: Boolean(reportData) },
  ];

  return (
    <div className="app-shell">
      <header className="navbar">
        <div className="navbar-inner">
          <button type="button" className="nav-brand" onClick={() => setScreen(0)}>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M5 10V6a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v4" />
              <path d="M4 10h16v4H4z" />
              <path d="M6 14v6M18 14v6" />
            </svg>
            SeatWise
          </button>
          <nav className="nav-links" aria-label="Main navigation">
            <button
              type="button"
              className={`nav-link ${screen === 0 ? "active" : ""}`}
              onClick={() => setScreen(0)}
            >
              Home
            </button>
            <button
              type="button"
              className={`nav-link ${screen > 0 ? "active" : ""}`}
              onClick={() => setScreen(screen === 0 ? 1 : screen)}
            >
              Generate
            </button>
            <a className="nav-link" href="/api/template" download>
              Template
            </a>
          </nav>
        </div>
      </header>

      <main className="page-wrap">
        {screen === 0 ? (
          <HomeScreen onStart={() => setScreen(1)} />
        ) : (
          <div className="card-shell">
            <nav className="stepper" aria-label="Seating workflow steps">
              {steps.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className={`step-item ${screen === s.id ? "active" : ""} ${screen > s.id ? "done" : ""}`}
                  disabled={!s.enabled}
                  onClick={() => setScreen(s.id)}
                >
                  <span className="step-circle">{screen > s.id ? "✓" : s.id}</span>
                  <span className="step-label">{s.label}</span>
                </button>
              ))}
            </nav>

            {screen === 1 && (
              <UploadScreen
                file={uploadedFile}
                summary={summary}
                loading={uploading}
                error={uploadError}
                onFileSelected={handleFileSelected}
                onNext={() => setScreen(2)}
              />
            )}

            {screen === 2 && summary && (
              <ConfigureScreen
                summary={summary}
                occupancy={occupancy}
                onOccupancyChange={setOccupancy}
                seed={seed}
                onSeedChange={setSeed}
                examDetails={examDetails}
                onExamDetailsChange={setExamDetails}
                rooms={rooms}
                onRoomsChange={setRooms}
                loading={allocating}
                error={allocError}
                onBack={() => setScreen(1)}
                onAllocate={handleAllocate}
              />
            )}

            {screen === 3 && allocation && (
              <SummaryScreen
                allocation={allocation}
                loading={generating}
                error={genError}
                onBack={() => setScreen(2)}
                onGenerateReports={handleGenerateReports}
              />
            )}

            {screen === 4 && reportData && (
              <ReportsScreen
                data={reportData}
                onPreview={setPreviewReport}
                onStartNew={handleReset}
              />
            )}
          </div>
        )}
      </main>

      <PdfPreviewModal report={previewReport} onClose={() => setPreviewReport(null)} />
    </div>
  );
}
