// Decimal fields come from Django REST Framework as strings ("12.50").
export type Decimal = string | number;

// ─── User & Auth ──────────────────────────────────────────────────────────────

export type UserRole = "SUPER_ADMIN" | "HR_MANAGER" | "DEPT_MANAGER" | "EMPLOYEE";

export interface User {
  id: string;
  email: string;
  /** may open the web dashboard now (Super Admins always) */
  web_access?: boolean;
  /** where HR lets the account sign in */
  web_enabled?: boolean;
  app_enabled?: boolean;
  first_name: string;
  last_name: string;
  full_name: string;
  avatar: string | null;
  role: UserRole;
  /** Custom permission role (null = the default role of the user's level). */
  access_role?: string | null;
  access_role_name?: string | null;
  /** Effective permission codes, e.g. "payroll.runs.prepare". */
  permissions?: string[];
  is_active: boolean;
  must_change_password?: boolean;
  preferred_language?: "ar" | "en";
  /** the dashboard's last appearance, restored on sign-in */
  preferred_theme?: "light" | "dark" | "";
  employee_id?: string | null;
  employee_code?: string | null;
  date_joined: string;
  last_login: string | null;
  /** users page (admin list) */
  department_name?: string | null;
  biometric_id?: string | null;
  devices_approved?: number;
  devices_pending?: number;
}

/** A named set of permissions on top of an access level. */
export interface AccessRole {
  id: string;
  name: string;
  description: string;
  base_role: Exclude<UserRole, "SUPER_ADMIN">;
  permissions: string[];
  is_system: boolean;
  user_count: number;
  /** last periodic access review (ISO/IEC 27001 A.5.18) */
  reviewed_at?: string | null;
  reviewed_by_name?: string | null;
  /** duties this role combines that should be split between people */
  conflicts?: PermissionConflict[];
  created_at?: string;
}

export type PermissionRisk = "low" | "medium" | "high" | "critical";
export interface PermissionConflict { a: string; b: string; key: string }

export interface PermissionCatalog {
  permissions: { code: string; module: string; feature: string; action: string; risk: PermissionRisk }[];
  conflicts: PermissionConflict[];
  allowed: Record<UserRole, string[]>;
  defaults: Record<UserRole, string[]>;
  review_days: number;
}

export interface AuthTokens {
  access: string;
  refresh: string;
  user?: User;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

// ─── Employee ─────────────────────────────────────────────────────────────────

export type DepartmentKind = "SECTOR" | "DIRECTORATE" | "DEPARTMENT";

export interface Department {
  id: string;
  /** shown name: the English one when the dashboard is in English and one was given */
  name: string;
  /** as typed (for editing) */
  name_base?: string;
  name_en?: string;
  code: string;
  description: string;
  head: string | null;
  head_name: string | null;
  parent: string | null;
  parent_name?: string | null;
  /** sector → directorate → department */
  kind: DepartmentKind;
  is_active: boolean;
  employee_count: number;
}

/** A job level the company names itself, ordered by `rank` (1 = highest). */
export interface JobGrade {
  id: string;
  name: string;
  name_base?: string;
  name_en?: string;
  description: string;
  /** the level's pay band (both optional) */
  salary_min?: string | null;
  salary_max?: string | null;
  rank: number;
  designation_count?: number;
}

export interface Designation {
  id: string;
  title: string;
  title_base?: string;
  title_en?: string;
  grade: string | null;
  grade_name: string | null;
  grade_salary_min?: string | null;
  grade_salary_max?: string | null;
  description: string;
  /** the job description (ISO 9001): what the role answers for, and what it takes */
  responsibilities?: string;
  qualifications?: string;
  employee_count?: number;
}

export type EmploymentStatus =
  | "ACTIVE"
  | "ON_LEAVE"
  | "PROBATION"
  | "SUSPENDED"
  | "TERMINATED"
  | "RESIGNED";

export interface Employee {
  id: string;
  user: string;
  /** mobile-app sign-in (list endpoint) */
  login_active?: boolean;
  /** where the account signs in (list endpoint) */
  web_enabled?: boolean;
  app_enabled?: boolean;
  last_login?: string | null;
  /** the permanent number (00042) */
  employee_id: string;
  /** as shown: the current unit's code + the number (ITD-00042) */
  employee_code: string;
  /** BOUND: an approved phone; WAITING: app on, phone not bound yet; null: no app access */
  phone_state?: "BOUND" | "WAITING" | null;
  /** may keep more than one approved phone */
  multi_device?: boolean;
  full_name: string;
  email: string;
  role: UserRole;
  department: string;
  department_name: string;
  /** null: no job assigned (its job was deleted) */
  designation: string | null;
  /** the units this person heads */
  headed_units?: { id: string; name: string; kind: DepartmentKind }[];
  designation_title: string | null;
  reports_to: string | null;
  reports_to_name: string | null;
  shift?: string | null;
  shift_name?: string | null;
  payroll_policy?: string | null;
  payroll_policy_name?: string | null;
  work_locations?: string[];
  remote_punch_allowed?: boolean;
  attendance_exempt?: boolean;
  phone_number: string;
  employment_status: EmploymentStatus;
  employment_type: string;
  date_of_joining: string;
  date_of_leaving: string | null;
  gender: string;
  profile_picture: string | null;
  base_salary?: Decimal;
  /** list only */
  open_investigations?: number;
  archived?: boolean;
}

// ─── Attendance ───────────────────────────────────────────────────────────────

export type AttendanceStatus =
  | "PRESENT"
  | "ABSENT"
  | "LATE"
  | "HALF_DAY"
  | "ON_LEAVE"
  | "ON_MISSION"
  | "HOLIDAY"
  | "WEEKEND";

export interface AttendanceRecord {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  department_name?: string;
  date: string;
  first_check_in: string | null;
  last_check_out: string | null;
  check_in_source?: string;
  check_out_source?: string;
  total_break_minutes: number;
  total_work_hours: Decimal;
  overtime_hours: Decimal;
  status: AttendanceStatus;
  is_late_entry: boolean;
  late_entry_minutes: number;
  is_early_exit: boolean;
  early_exit_minutes: number;
  excused_minutes?: number;
  remarks: string;
  is_manually_adjusted: boolean;
}

export interface MonthlySummary {
  employee_id: string;
  employee_code: string;
  year: number;
  month: number;
  working_days: number;
  present_days: number;
  late_days: number;
  absent_days: number;
  half_days: number;
  leave_days: number;
  paid_leave_days: number;
  unpaid_leave_days: number;
  mission_days: number;
  late_count: number;
  total_late_minutes: number;
  total_work_hours: number;
  total_overtime_hours: number;
}

export interface TeamTodayRow {
  employee: string;
  employee_code: string;
  employee_name: string;
  department_name: string;
  state: "present" | "late" | "not_checked_in" | "on_leave" | "day_off";
  first_check_in: string | null;
  last_check_out: string | null;
  late_entry_minutes: number;
}

export interface TeamToday {
  date: string;
  counts: Record<string, number>;
  employees: TeamTodayRow[];
}

export interface WorkLocation {
  id: string;
  name: string;
  address: string;
  latitude: Decimal;
  longitude: Decimal;
  radius_meters: number;
  /** the Google Maps link the point came from */
  map_url?: string;
  wifi_bssids: string[];
  is_active: boolean;
}

export interface Holiday {
  id: string;
  name: string;
  date: string;
  end_date: string | null;
  is_paid: boolean;
  description: string;
}

export interface Shift {
  id: string;
  name: string;
  start_time: string;
  end_time: string;
  grace_period_minutes: number;
  early_exit_grace_minutes: number;
  weekend_days: number[];
  crosses_midnight: boolean;
  duration_hours: number;
  employee_count?: number;
}

/** Sent with a shift: who should work it as their regular shift. */
export interface ShiftApply {
  apply_to?: "keep" | "company" | "departments" | "employees";
  apply_departments?: string[];
  apply_employees?: string[];
}

export interface ShiftAssignment {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  department_name: string | null;
  shift: string;
  shift_name: string;
  shift_start: string;
  shift_end: string;
  start_date: string;
  end_date: string | null;
  note: string;
  created_at: string;
}

export interface BiometricDevice {
  id: string;
  name: string;
  ip_address: string;
  port: number;
  device_uid: string;
  location: string;
  is_active: boolean;
  punch_mode: "STATE" | "FIRST_LAST";
  last_sync_time: string | null;
  status: "ONLINE" | "OFFLINE" | "SYNCING" | "ERROR";
  last_error: string;
}

export interface MobileDevice {
  id: string;
  user: string;
  user_email: string;
  user_name: string;
  employee_code?: string | null;
  department_name?: string | null;
  approved_by_name?: string | null;
  approved_at?: string | null;
  /** the employee's other approved phone(s): "replace" blocks them */
  replaces?: string[];
  /** the employee may keep several approved phones */
  multi_device?: boolean;
  device_id: string;
  platform: "ANDROID" | "IOS" | "WEB";
  device_model: string;
  os_version: string;
  app_version: string;
  status: "PENDING" | "APPROVED" | "BLOCKED";
  last_seen_at: string | null;
  is_active: boolean;
  created_at: string;
}

export interface MobilePunch {
  id: string;
  employee_name: string;
  employee_code: string;
  punch_type: "CHECK_IN" | "CHECK_OUT";
  timestamp: string;
  result: "ACCEPTED" | "REJECTED";
  rejection_reason: string;
  rejection_message: string;
  location_name: string | null;
  distance_meters: number | null;
  accuracy_meters: number | null;
  device_model: string | null;
}

// ─── Payroll ──────────────────────────────────────────────────────────────────

export type PayrollStatus = "DRAFT" | "PROCESSING" | "COMPLETED" | "APPROVED" | "PAID" | "CANCELLED";

export interface PayrollRun {
  id: string;
  title: string;
  year: number;
  month: number;
  status: PayrollStatus;
  total_gross: Decimal;
  total_deductions: Decimal;
  total_net: Decimal;
  total_employer_cost?: Decimal;
  employee_count: number;
  processed_by_name: string | null;
  approved_by_name?: string | null;
  errors?: { employee: string; error: string }[];
  created_at?: string;
}

export interface PayslipLineItem {
  id: string;
  component_name: string;
  component_type: "EARNING" | "DEDUCTION" | "TAX";
  amount: Decimal;
}

export interface Payslip {
  id: string;
  payroll_run: string;
  year: number;
  month: number;
  run_status: PayrollStatus;
  employee: string;
  employee_name: string;
  employee_code: string;
  base_salary: Decimal;
  gross_salary: Decimal;
  total_deductions: Decimal;
  total_tax: Decimal;
  net_salary: Decimal;
  working_days: number;
  present_days: number;
  absent_days: number;
  unpaid_days: Decimal;
  overtime_hours: Decimal;
  overtime_pay: Decimal;
  insurance_employee: Decimal;
  insurance_employer?: Decimal;
  loan_deduction: Decimal;
  absence_deduction?: Decimal;
  late_deduction?: Decimal;
  policy_name?: string;
  line_items: PayslipLineItem[];
  created_at: string;
}

export type LatePenaltyMode = "NONE" | "HALF_DAY_OVER_LIMIT" | "PER_MINUTE" | "TIERED";

export interface LateTier {
  from_minutes: number;
  days: number;
}

/** Company payroll rules for a group of employees. */
export interface PayrollPolicy {
  id: string;
  name: string;
  description: string;
  is_default: boolean;
  is_active: boolean;
  rate_base: "BASIC" | "TOTAL";
  daily_rate_divisor: Decimal;
  hourly_rate_divisor: Decimal;
  overtime_multiplier: Decimal;
  rest_day_multiplier: Decimal;
  deduct_absences: boolean;
  absence_penalty_days: Decimal;
  late_penalty_mode: LatePenaltyMode;
  late_allowance_minutes: number;
  late_penalty_days: Decimal;
  late_tiers: LateTier[];
  late_forgiven_times: number;
  apply_social_insurance: boolean;
  apply_income_tax: boolean;
  employee_count: number;
}

export interface PolicyMember {
  id: string;
  employee_id: string;
  employee_code: string;
  full_name: string;
  department_name: string | null;
  is_insured: boolean;
}

/** Statutory figures, the same for everyone (insurance & income tax). */
export interface PayrollStatutory {
  insurance_employee_rate: Decimal;
  insurance_employer_rate: Decimal;
  insurance_min_wage: Decimal;
  insurance_max_wage: Decimal;
  personal_exemption_annual: Decimal;
  tax_brackets: { up_to: number | null; rate: number }[];
  updated_at?: string;
}

export type ComponentType = "EARNING" | "DEDUCTION" | "TAX";

export interface SalaryComponent {
  id: string;
  name: string;
  code: string;
  component_type: ComponentType;
  calculation_method: "FIXED" | "PERCENTAGE";
  default_amount: Decimal;
  percentage_of_base: Decimal;
  is_taxable: boolean;
  is_active: boolean;
  description: string;
}

export interface StructureComponent {
  id?: string;
  component: string;
  component_name?: string;
  component_type?: ComponentType;
  override_amount: Decimal | null;
  override_percentage: Decimal | null;
}

export interface SalaryStructure {
  id: string;
  name: string;
  description: string;
  base_salary: Decimal;
  is_active: boolean;
  structure_components: StructureComponent[];
  employee_count: number;
}

export interface LoanInstallment {
  id: string;
  year: number;
  month: number;
  amount: Decimal;
  is_paid: boolean;
}

export interface Loan {
  id: string;
  employee: string;
  employee_name: string;
  request: string | null;
  amount: Decimal;
  installments_count: number;
  start_year: number;
  start_month: number;
  status: "ACTIVE" | "PAID" | "CANCELLED";
  notes: string;
  paid_amount: Decimal;
  remaining_amount: Decimal;
  installments: LoanInstallment[];
  created_at: string;
}

// ─── Leave ────────────────────────────────────────────────────────────────────

export type WorkflowStatus = "PENDING" | "MANAGER_APPROVED" | "APPROVED" | "REJECTED" | "CANCELLED";

export interface LeaveType {
  id: string;
  name: string;
  code: string;
  max_days_per_year: number;
  is_paid: boolean;
  requires_attachment: boolean;
  /** an acting employee (القائم بالعمل) must be named */
  requires_substitute: boolean;
  min_notice_days: number;
  is_active: boolean;
}

export type SubstituteStatus = "" | "PENDING" | "ACCEPTED" | "DECLINED";

export interface SubstituteCandidate {
  id: string;
  full_name: string;
  employee_code: string;
  designation_title: string | null;
  department_name: string | null;
  same_unit: boolean;
  is_manager: boolean;
  /** on_leave | acting (someone else) in the chosen dates */
  busy: "on_leave" | "acting" | null;
}

export interface LeaveBalance {
  id: string;
  leave_type: string;
  leave_type_name: string;
  leave_type_code: string;
  is_paid: boolean;
  year: number;
  total_allocated: Decimal;
  carried_forward: Decimal;
  total_used: Decimal;
  total_remaining: Decimal;
  pending_days: Decimal;
}

export interface LeaveRequest {
  id: string;
  employee: string;
  employee_name: string;
  employee_code?: string;
  leave_type: string;
  leave_type_name: string;
  start_date: string;
  end_date: string;
  is_half_day?: boolean;
  total_days: Decimal;
  reason: string;
  status: WorkflowStatus;
  manager_approved_by_name?: string | null;
  reviewed_by_name: string | null;
  review_date: string | null;
  review_remarks: string | null;
  can_cancel?: boolean;
  /** HR may edit (before final approval; approved leaves too with leaves.approve) */
  can_edit?: boolean;
  /** Filed by HR on the employee's behalf */
  entered_by_hr?: boolean;
  created_by_name?: string | null;
  attachment?: string | null;
  created_at?: string;
  /** the acting employee (القائم بالعمل) */
  substitute?: string | null;
  substitute_name?: string | null;
  substitute_code?: string | null;
  substitute_status?: SubstituteStatus;
  substitute_note?: string;
  can_respond?: boolean;
  can_change_substitute?: boolean;
  requires_substitute?: boolean;
}

// ─── Employee requests (permissions, missions, …) ─────────────────────────────

export type RequestType =
  | "PERMISSION"
  | "MISSION"
  | "WORK_FROM_HOME"
  | "ATTENDANCE_CORRECTION"
  | "SALARY_ADVANCE"
  | "SALARY_INCREASE"
  | "SALARY_CERTIFICATE"
  | "EXPERIENCE_LETTER"
  | "OTHER";

export interface EmployeeRequest {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  request_type: RequestType;
  request_type_display: string;
  status: WorkflowStatus;
  status_display: string;
  start_date: string | null;
  end_date: string | null;
  from_time: string | null;
  to_time: string | null;
  permission_kind: string;
  duration_minutes: number;
  corrected_check_in: string | null;
  corrected_check_out: string | null;
  destination: string;
  amount: Decimal | null;
  installments: number;
  addressed_to: string;
  reason: string;
  result_file: string | null;
  manager_approved_by_name: string | null;
  reviewed_by_name: string | null;
  review_remarks: string;
  can_cancel: boolean;
  can_edit?: boolean;
  entered_by_hr?: boolean;
  created_by_name?: string | null;
  /** SALARY_INCREASE: basic salary today (hidden from viewers without salary access) */
  current_salary?: Decimal | null;
  created_at: string;
}

// ─── Notifications ────────────────────────────────────────────────────────────

export interface Notification {
  id: string;
  title: string;
  message: string;
  category?: string;
  is_read: boolean;
  link: string | null;
  data?: Record<string, string>;
  created_at: string;
}

export interface Announcement {
  id: string;
  title: string;
  body: string;
  audience: "ALL" | "DEPARTMENTS";
  departments: string[];
  is_pinned: boolean;
  send_push?: boolean;
  notify_web?: boolean;
  publish_at: string;
  expires_at: string | null;
  is_read: boolean;
  created_by_name: string | null;
  created_at: string;
}

// ─── Assets ───────────────────────────────────────────────────────────────────

export type CustodyKind = "ITEM" | "CASH";
export type AssetCondition = "NEW" | "USED" | "GOOD" | "FAIR" | "DAMAGED" | "DISPOSED";

/** A specification field of a custody category ("RAM", "Plate number" …). */
export interface SpecField {
  key: string;
  label: string;
  type: "text" | "number" | "date";
  required: boolean;
}

export interface AssetCategory {
  id: string;
  name: string;
  description: string;
  kind: CustodyKind;
  code_prefix: string;
  requires_serial: boolean;
  fields: SpecField[];
  asset_count: number;
  /** the code the next custody of this category will get */
  next_code: string;
}

export interface Asset {
  id: string;
  name: string;
  /** generated from the category's prefix; never typed or reused */
  asset_tag: string;
  category: string;
  category_name: string;
  kind: CustodyKind;
  serial_number: string | null;
  specs: Record<string, string>;
  purchase_date: string | null;
  /** an item's cost, or a cash fund's usual amount */
  purchase_cost: Decimal;
  condition: AssetCondition;
  /** SETTLED: cash closed for good, kept as the record */
  status: CustodyStatus;
  /** items: the store it sits in (or returns to); cash: null */
  store: string | null;
  store_name: string | null;
  description: string;
  holder: { id: string; employee: string; employee_name: string; employee_code: string; assigned_date: string; amount: Decimal | null; signed: boolean; assigned_by_name: string | null } | null;
  /** the latest handover in full (cash: the advance and its settlement) */
  last: AssetAssignment | null;
  handovers: number;
  /** closed: can't be edited, handed over or deleted */
  locked: boolean;
}

export type CustodyStatus = "AVAILABLE" | "ASSIGNED" | "IN_MAINTENANCE" | "RETIRED" | "SETTLED";

/** A company store holding the items that are not with an employee. */
export interface AssetStore {
  id: string;
  name: string;
  location: string;
  description: string;
  is_active: boolean;
  /** items in it now (not with an employee) */
  item_count: number;
}

export interface CustodySummary {
  items: number;
  items_in_stores: number;
  stores: number;
  /** how many items / cash custodies in each status */
  item_statuses: Partial<Record<CustodyStatus, number>>;
  cash_statuses: Partial<Record<CustodyStatus, number>>;
  items_assigned: number;
  items_available: number;
  items_out_of_service: number;
  cash_open: number;
  cash_out: Decimal;
  cash_settled: number;
  shortages: Decimal;
}

/** A handover of a custody to an employee, until it is returned (item) or settled (cash). */
export interface AssetAssignment {
  id: string;
  asset: string;
  asset_name: string;
  asset_tag: string;
  kind: CustodyKind;
  category_name: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  assigned_date: string;
  assigned_by_name: string | null;
  notes: string;
  handover_condition: AssetCondition | "";
  amount: Decimal | null;
  state: "ACTIVE" | "RETURNED" | "SETTLED";
  is_current: boolean;
  returned_date: string | null;
  closed_by_name: string | null;
  return_condition: AssetCondition | "";
  return_store_name: string | null;
  spent_amount: Decimal | null;
  returned_amount: Decimal | null;
  /** > 0 still due from the employee, < 0 owed to them */
  balance: Decimal | null;
  close_notes: string;
  shortage_resolution: ShortageResolution | "";
  shortage_reason: string;
  /** salary deduction: over how many payroll months, starting YYYY-MM */
  shortage_installments: number | null;
  shortage_start: string | null;
  /** RECEIPT: settlement receipts; SIGNED_ACK: the acknowledgment signed by the employee */
  attachments: { id: string; kind: "RECEIPT" | "SIGNED_ACK"; name: string; content_type: string; size: number }[];
}

export type ShortageResolution = "SALARY_DEDUCTION" | "TASK_REWARD" | "ACCOUNTS" | "OTHER";

// ─── Dashboard ────────────────────────────────────────────────────────────────

export interface DashboardData {
  headcount: {
    total: number;
    new_this_month: number;
    by_department: { department: string; count: number }[];
    by_status: { employment_status: string; count: number }[];
  };
  today: {
    date: string;
    expected: number;
    checked_in: number;
    late: number;
    checked_out: number;
    on_leave: number;
    on_mission: number;
    not_checked_in: number;
    is_working_day: boolean;
  };
  attendance_trend: { date: string; present: number; late: number; absent: number; on_leave: number }[];
  month_status_distribution: { status: string; count: number }[];
  pending_approvals: { leaves: number; requests: number };
  celebrations: { type: "birthday" | "anniversary"; date: string; years: number | null; employee_name: string; department_name: string }[];
  payroll?: { year: number; month: number; status: string; total_gross: Decimal; total_net: Decimal; employee_count: number } | null;
  expiring_documents?: number;
  devices_pending_approval?: number;
}

// ─── API Response ─────────────────────────────────────────────────────────────

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiEnvelope<T> {
  success: boolean;
  message?: string;
  data: T;
}

export interface ApiError {
  success: false;
  detail: string;
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
  };
}

// ─── Administrative actions ───────────────────────────────────────────────────

export type ActionType =
  | "INVESTIGATION"
  | "PRECAUTIONARY_SUSPENSION"
  | "NOTICE"
  | "WARNING"
  | "DEDUCTION"
  | "SUSPENSION"
  | "RAISE_POSTPONEMENT"
  | "PROMOTION_POSTPONEMENT"
  | "REWARD"
  | "PROMOTION"
  | "TRANSFER"
  | "DEMOTION"
  | "TERMINATION";

export type ActionStatus = "OPEN" | "CLOSED" | "CANCELLED";

export interface EmployeeAction {
  id: string;
  reference: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  department_name: string;
  employment_status: EmploymentStatus;
  action_type: ActionType;
  status: ActionStatus;
  action_date: string;
  subject: string;
  details: string;
  parent: string | null;
  parent_reference: string | null;
  children: { id: string; reference: string; action_type: ActionType; status: ActionStatus }[];
  start_date: string | null;
  end_date: string | null;
  period_days: number | null;
  pay_percent: number;
  days: string | null;
  amount: string | null;
  payroll_month: string | null;
  investigation_at: string | null;
  investigator: string;
  outcome: "" | "CLEARED" | "PENALIZED";
  outcome_notes: string;
  termination_reason: string;
  disable_login: boolean;
  visible_to_employee: boolean;
  designation_title: string;
  new_designation: string | null;
  new_designation_title: string | null;
  new_department: string | null;
  new_department_name: string | null;
  new_salary: string | null;
  previous_designation_title: string | null;
  previous_department_name: string | null;
  previous_salary: string | null;
  created_by_name: string | null;
  closed_by_name: string | null;
  closed_at: string | null;
  cancel_reason: string;
  created_at: string;
}
