export type Severity = "error" | "warning";
export type OccupancyMode = 1 | 2;

export interface ValidationIssue {
  severity: Severity;
  code: string;
  message: string;
  sheet: string | null;
  row: number | null;
  field: string | null;
}

export interface ExamDetails {
  institution_name: string;
  institution_code: string;
  examination_title: string;
  examination_date: string;
  course_and_semester: string;
  subject_code: string;
}

export interface EditableRoom {
  id: string;
  selected: boolean;
  room_no: string;
  rows: number;
  columns: number;
  seats_per_column: string;
  block: string;
  floor: string;
  invigilator_1: string;
  invigilator_2: string;
}

export interface RoomSummaryInfo {
  room_no: string;
  rows: number;
  columns: number;
  seats_per_column: number[];
  active_desk_count: number;
  official_capacity: number | null;
  effective_capacity: number;
  double_capacity: number;
  parity_0_capacity: number;
  parity_1_capacity: number;
  max_parity_capacity: number;
  block: string;
  floor: string;
  invigilator_1: string;
  invigilator_2: string;
  order_index: number;
  is_irregular: boolean;
}

export interface BranchSummaryInfo {
  branch: string;
  total: number;
  regular: number;
  ex_student: number;
  first_roll: string;
  last_roll: string;
}

export interface ValidationSummary {
  valid: boolean;
  filename: string;
  student_count: number;
  branch_count: number;
  branches: string[];
  branch_breakdown: BranchSummaryInfo[];
  room_count: number;
  total_desks: number;
  total_capacity: number;
  double_capacity: number;
  max_single_branch_count: number;
  max_single_branch_name: string;
  max_parity_capacity: number;
  exam_details: ExamDetails;
  rooms: RoomSummaryInfo[];
  errors: ValidationIssue[];
  warnings: ValidationIssue[];
  detected_sheets: string[];
}

export interface ValidateResponse {
  summary: ValidationSummary;
}

export interface BranchDistributionRow {
  branch: string;
  students: number;
  rooms: number;
  status: string;
}

export interface AllocationCheck {
  label: string;
  passed: boolean;
}

export interface AllocateResponse {
  status: string;
  occupancy: OccupancyMode;
  seed: number;
  total_students: number;
  branch_count: number;
  active_rooms: number;
  configured_rooms: number;
  total_capacity: number;
  capacity_status: string;
  branch_distribution: BranchDistributionRow[];
  verification_checks: AllocationCheck[];
}

export interface ReportInfo {
  key: "room_chart" | "room_summary" | "board_summary";
  title: string;
  description: string;
  filename: string;
  pages: number;
  size_bytes: number;
  content_base64: string;
  blob_url: string;
}

export interface Reconciliation {
  input_count: number;
  room_chart_count: number;
  room_summary_count: number;
  board_summary_count: number;
  active_rooms: number;
  configured_rooms: number;
  branches: number;
}

export interface GenerateApiResponse {
  status: string;
  occupancy: OccupancyMode;
  seed: number;
  reconciled: boolean;
  reconciliation: Reconciliation;
  reports: Omit<ReportInfo, "blob_url">[];
  zip_filename: string;
  zip_size_bytes: number;
  zip_base64: string;
}

export interface GenerateState {
  status: string;
  occupancy: OccupancyMode;
  seed: number;
  reconciled: boolean;
  reconciliation: Reconciliation;
  reports: ReportInfo[];
  zip_filename: string;
  zip_size_bytes: number;
  zip_blob_url: string;
}
