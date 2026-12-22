import { useMemo, useState } from "react";
import type {
  EditableRoom,
  ExamDetails,
  OccupancyMode,
  ValidationSummary,
} from "../types";

interface ConfigureScreenProps {
  summary: ValidationSummary;
  occupancy: OccupancyMode;
  onOccupancyChange: (mode: OccupancyMode) => void;
  seed: number;
  onSeedChange: (seed: number) => void;
  examDetails: ExamDetails;
  onExamDetailsChange: (next: ExamDetails) => void;
  rooms: EditableRoom[];
  onRoomsChange: (rooms: EditableRoom[]) => void;
  loading: boolean;
  error: string | null;
  onBack: () => void;
  onAllocate: () => void;
}

export function calcDeskCount(room: EditableRoom): number {
  const spc = room.seats_per_column.trim();
  if (spc) {
    const nums = spc
      .split(/[,;/\s]+/)
      .map((t) => Number(t))
      .filter((n) => Number.isInteger(n) && n > 0);
    if (nums.length > 0) {
      return nums.reduce((a, b) => a + b, 0);
    }
  }
  const r = Math.max(0, Math.floor(Number(room.rows) || 0));
  const c = Math.max(0, Math.floor(Number(room.columns) || 0));
  return r * c;
}

export function ConfigureScreen({
  summary,
  occupancy,
  onOccupancyChange,
  seed,
  onSeedChange,
  examDetails,
  onExamDetailsChange,
  rooms,
  onRoomsChange,
  loading,
  error,
  onBack,
  onAllocate,
}: ConfigureScreenProps) {
  const [showExam, setShowExam] = useState(!summary.exam_details.institution_name);
  const [showRooms, setShowRooms] = useState(true);
  const [query, setQuery] = useState("");

  const activeRooms = useMemo(() => rooms.filter((r) => r.selected), [rooms]);

  const totalDesks = useMemo(
    () => activeRooms.reduce((acc, r) => acc + calcDeskCount(r), 0),
    [activeRooms],
  );
  const singleCap = totalDesks;
  const doubleCap = totalDesks * 2;
  const chosenCap = occupancy === 1 ? singleCap : doubleCap;

  const filteredRooms = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return rooms;
    return rooms.filter(
      (r) =>
        r.room_no.toLowerCase().includes(q) ||
        r.block.toLowerCase().includes(q) ||
        r.floor.toLowerCase().includes(q) ||
        r.invigilator_1.toLowerCase().includes(q),
    );
  }, [rooms, query]);

  const updateRoom = (id: string, patch: Partial<EditableRoom>) => {
    onRoomsChange(rooms.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  };

  const addRoom = () => {
    const nextIdx = rooms.length + 1;
    onRoomsChange([
      ...rooms,
      {
        id: `custom-${Date.now()}-${nextIdx}`,
        selected: true,
        room_no: `Room-${nextIdx}`,
        rows: 6,
        columns: 5,
        seats_per_column: "",
        block: "",
        floor: "",
        invigilator_1: "",
        invigilator_2: "",
      },
    ]);
  };

  const removeRoom = (id: string) => {
    onRoomsChange(rooms.filter((r) => r.id !== id));
  };

  const updateExam = (key: keyof ExamDetails, value: string) => {
    onExamDetailsChange({ ...examDetails, [key]: value });
  };

  const hasInvalidSelected = activeRooms.some(
    (r) => !r.room_no.trim() || calcDeskCount(r) <= 0,
  );
  const insufficient = chosenCap < summary.student_count || activeRooms.length === 0;

  return (
    <section aria-labelledby="config-title">
      <h2 id="config-title" className="section-title">
        Seating Configuration
      </h2>
      <p className="section-sub">
        Choose desk occupancy and configure which rooms and capacities to use.
      </p>

      <div className="occupancy-grid" role="radiogroup" aria-label="Desk occupancy mode">
        <button
          type="button"
          role="radio"
          aria-checked={occupancy === 1}
          className={`occupancy-card ${occupancy === 1 ? "selected" : ""}`}
          onClick={() => onOccupancyChange(1)}
        >
          <span className="occupancy-radio" aria-hidden="true" />
          <div className="occupancy-icon" aria-hidden="true">
            <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
              <rect x="4" y="10" width="16" height="4" rx="1" />
              <circle cx="12" cy="6" r="2.2" />
              <path d="M6 14v5M18 14v5" />
            </svg>
          </div>
          <h3>Single Occupancy</h3>
          <p>1 Student per Desk</p>
          <div className="occupancy-cap">Capacity: {singleCap.toLocaleString()} seats</div>
        </button>

        <button
          type="button"
          role="radio"
          aria-checked={occupancy === 2}
          className={`occupancy-card ${occupancy === 2 ? "selected" : ""}`}
          onClick={() => onOccupancyChange(2)}
        >
          <span className="occupancy-radio" aria-hidden="true" />
          <div className="occupancy-icon" aria-hidden="true">
            <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
              <rect x="3" y="11" width="18" height="4" rx="1" />
              <circle cx="8.5" cy="6.5" r="2" />
              <circle cx="15.5" cy="6.5" r="2" />
              <path d="M5 15v4M19 15v4" />
            </svg>
          </div>
          <h3>Double Occupancy</h3>
          <p>2 Students per Desk</p>
          <div className="occupancy-cap">Capacity: {doubleCap.toLocaleString()} seats</div>
        </button>
      </div>

      <div className="info-banner">
        <span style={{ fontWeight: 700, color: "var(--blue)" }}>&#9432;</span>
        <div>
          <strong>Allocation Rule:</strong> Students from different branches will be
          seated in alternate positions (horizontally and vertically) with branch-wise
          enrollment sequence maintained.
          {occupancy === 2 && (
            <> In Double Occupancy, both students on the same desk belong to different branches.</>
          )}
        </div>
      </div>

      <div className="seed-row">
        <div>
          <strong>Random Seed (Reproducible):</strong>{" "}
          <span style={{ color: "var(--muted)" }}>
            Same seed produces identical randomized branch interleaving.
          </span>
        </div>
        <div className="seed-controls">
          <input
            type="number"
            className="seed-input"
            value={seed}
            aria-label="Random seed"
            onChange={(e) => onSeedChange(Number(e.target.value) || 0)}
          />
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onSeedChange(Math.floor(Math.random() * 900000) + 100000)}
          >
            Shuffle Seed
          </button>
        </div>
      </div>

      {/* Editable College & Exam Details (No Subject / Paper Code) */}
      <div className="collapse-box">
        <button
          type="button"
          className="collapse-trigger"
          aria-expanded={showExam}
          onClick={() => setShowExam((v) => !v)}
        >
          <span>
            College &amp; Exam Details{" "}
            <span style={{ color: "var(--muted)", fontWeight: 400 }}>
              ({examDetails.institution_name || "Click to enter college name"})
            </span>
          </span>
          <span>{showExam ? "▲" : "▼"}</span>
        </button>
        {showExam && (
          <div className="collapse-body">
            <div className="form-grid">
              <div className="form-field span-2">
                <label htmlFor="cfg-inst">Institution / College Name</label>
                <input
                  id="cfg-inst"
                  type="text"
                  placeholder="Enter college name"
                  value={examDetails.institution_name}
                  onChange={(e) => updateExam("institution_name", e.target.value)}
                />
              </div>
              <div className="form-field">
                <label htmlFor="cfg-code">Institution Code</label>
                <input
                  id="cfg-code"
                  type="text"
                  placeholder="e.g. 0827"
                  value={examDetails.institution_code}
                  onChange={(e) => updateExam("institution_code", e.target.value)}
                />
              </div>
              <div className="form-field span-2">
                <label htmlFor="cfg-title">Examination Title</label>
                <input
                  id="cfg-title"
                  type="text"
                  placeholder="e.g. End Semester Examination 2026"
                  value={examDetails.examination_title}
                  onChange={(e) => updateExam("examination_title", e.target.value)}
                />
              </div>
              <div className="form-field">
                <label htmlFor="cfg-date">Examination Date</label>
                <input
                  id="cfg-date"
                  type="text"
                  placeholder="e.g. 10 August 2026"
                  value={examDetails.examination_date}
                  onChange={(e) => updateExam("examination_date", e.target.value)}
                />
              </div>
              <div className="form-field span-2">
                <label htmlFor="cfg-course">Course &amp; Semester</label>
                <input
                  id="cfg-course"
                  type="text"
                  placeholder="e.g. B.Tech - Semester II"
                  value={examDetails.course_and_semester}
                  onChange={(e) => updateExam("course_and_semester", e.target.value)}
                />
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Editable Rooms & Capacity Table (OPEN by default!) */}
      <div className="collapse-box">
        <button
          type="button"
          className="collapse-trigger"
          aria-expanded={showRooms}
          onClick={() => setShowRooms((v) => !v)}
        >
          <span>
            Rooms &amp; Capacity Editor{" "}
            <span style={{ color: "var(--muted)", fontWeight: 400 }}>
              ({activeRooms.length} of {rooms.length} selected &bull;{" "}
              {chosenCap.toLocaleString()} seats for {summary.student_count.toLocaleString()}{" "}
              students)
            </span>
          </span>
          <span>{showRooms ? "▲" : "▼"}</span>
        </button>
        {showRooms && (
          <div className="collapse-body">
            <div className="rooms-toolbar">
              <input
                type="search"
                className="room-search"
                placeholder="Search room, block, floor…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                aria-label="Search rooms"
              />
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                <button type="button" className="btn btn-primary btn-sm" onClick={addRoom}>
                  + Add Room
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onRoomsChange(rooms.map((r) => ({ ...r, selected: true })))}
                >
                  Select All
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onRoomsChange(rooms.map((r) => ({ ...r, selected: false })))}
                >
                  Clear
                </button>
              </div>
            </div>
            <div className="rooms-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th style={{ width: "36px" }}>Use</th>
                    <th style={{ minWidth: "92px" }}>Room No</th>
                    <th>Rows</th>
                    <th>Cols</th>
                    <th style={{ minWidth: "120px" }}>Seats/Col (opt.)</th>
                    <th style={{ minWidth: "66px" }}>Block</th>
                    <th style={{ minWidth: "66px" }}>Floor</th>
                    <th style={{ minWidth: "110px" }}>Invigilator</th>
                    <th className="num">Cap</th>
                    <th style={{ width: "36px" }} />
                  </tr>
                </thead>
                <tbody>
                  {filteredRooms.map((r) => {
                    const desks = calcDeskCount(r);
                    const cap = desks * occupancy;
                    return (
                      <tr key={r.id} className={r.selected ? "" : "is-unchecked"}>
                        <td>
                          <input
                            type="checkbox"
                            checked={r.selected}
                            onChange={(e) => updateRoom(r.id, { selected: e.target.checked })}
                            aria-label={`Select room ${r.room_no}`}
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            className="cell-input"
                            value={r.room_no}
                            onChange={(e) => updateRoom(r.id, { room_no: e.target.value })}
                            aria-label="Room No"
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            min={1}
                            className="cell-input num-in"
                            value={r.rows}
                            onChange={(e) =>
                              updateRoom(r.id, { rows: Math.max(0, Number(e.target.value)) })
                            }
                            aria-label="Rows"
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            min={1}
                            className="cell-input num-in"
                            value={r.columns}
                            onChange={(e) =>
                              updateRoom(r.id, { columns: Math.max(0, Number(e.target.value)) })
                            }
                            aria-label="Columns"
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            className="cell-input"
                            placeholder="e.g. 5,6,6,7"
                            value={r.seats_per_column}
                            onChange={(e) =>
                              updateRoom(r.id, { seats_per_column: e.target.value })
                            }
                            aria-label="Seats per Column"
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            className="cell-input text"
                            value={r.block}
                            onChange={(e) => updateRoom(r.id, { block: e.target.value })}
                            aria-label="Block"
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            className="cell-input text"
                            value={r.floor}
                            onChange={(e) => updateRoom(r.id, { floor: e.target.value })}
                            aria-label="Floor"
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            className="cell-input text"
                            placeholder="Name"
                            value={r.invigilator_1}
                            onChange={(e) => updateRoom(r.id, { invigilator_1: e.target.value })}
                            aria-label="Invigilator"
                          />
                        </td>
                        <td className="num mono">
                          <strong>{cap}</strong>
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn-del"
                            title="Remove room"
                            aria-label={`Remove room ${r.room_no}`}
                            onClick={() => removeRoom(r.id)}
                          >
                            &times;
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
                <tfoot>
                  <tr>
                    <td colSpan={8}>
                      Selected Total: {activeRooms.length} room(s) &bull;{" "}
                      {totalDesks.toLocaleString()} desk(s)
                    </td>
                    <td className="num mono">{chosenCap.toLocaleString()}</td>
                    <td />
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>
        )}
      </div>

      {hasInvalidSelected && (
        <div className="alert alert-error" role="alert">
          Every selected room must have a Room No and positive capacity (Rows &times; Columns
          or valid Seats/Col).
        </div>
      )}

      {insufficient && (
        <div className="alert alert-error" role="alert">
          {activeRooms.length === 0
            ? "Please select or add at least one room."
            : `Selected capacity (${chosenCap.toLocaleString()}) is less than total students (${summary.student_count.toLocaleString()}). Increase room capacity, add rooms, or switch to Double Occupancy.`}
        </div>
      )}

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {loading && (
        <div className="loading-line" aria-live="polite">
          <span className="spinner" aria-hidden="true" />
          <span>Running randomized branch-alternate allocation&hellip;</span>
        </div>
      )}

      <div className="action-bar">
        <button type="button" className="btn btn-secondary" onClick={onBack}>
          &larr; Back
        </button>
        <button
          type="button"
          className="btn btn-primary"
          disabled={insufficient || hasInvalidSelected || loading}
          onClick={onAllocate}
        >
          Generate Allocation &rarr;
        </button>
      </div>
    </section>
  );
}
