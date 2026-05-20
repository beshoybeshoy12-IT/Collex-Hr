// ─── User & Auth ──────────────────────────────────────────────────────────────

export type UserRole = "SUPER_ADMIN" | "HR_MANAGER" | "DEPT_MANAGER" | "EMPLOYEE";

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  date_joined: string;
  last_login: string | null;
}

export interface AuthTokens {
  access: string;
  refresh: string;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

// ─── Employee ─────────────────────────────────────────────────────────────────

export interface Department {
  id: string;
  name: string;
  code: string;
  description: string;
  head: string | null;
  head_name: string | null;
  parent: string | null;
  is_active: boolean;
  employee_count: number;
}

export interface Designation {
  id: string;
  title: string;
  level: number;
  description: string;
}

export interface Employee {
  id: string;
  user: string;
  employee_id: string;
  full_name: string;
  email: string;
  role: UserRole;
  department: string;
  department_name: string;
  designation: string;
  designation_title: string;
  reports_to: string | null;
  reports_to_name: string | null;
  phone_number: string;
  employment_status: EmploymentStatus;
  employment_type: string;
  date_of_joining: string;
  date_of_leaving: string | null;
  gender: string;
  profile_picture: string | null;
}

export type EmploymentStatus =
  | "ACTIVE"
  | "ON_LEAVE"
  | "PROBATION"
  | "SUSPENDED"
  | "TERMINATED"
  | "RESIGNED";

// ─── Attendance ───────────────────────────────────────────────────────────────

export type AttendanceStatus =
  | "PRESENT"
  | "ABSENT"
  | "LATE"
  | "HALF_DAY"
  | "ON_LEAVE"
  | "HOLIDAY"
  | "WEEKEND";

export interface AttendanceRecord {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  date: string;
  first_check_in: string | null;
  last_check_out: string | null;
  total_break_minutes: number;
  total_work_hours: number;
  overtime_hours: number;
  status: AttendanceStatus;
  is_late_entry: boolean;
  late_entry_minutes: number;
  is_early_exit: boolean;
  early_exit_minutes: number;
  remarks: string;
  is_manually_adjusted: boolean;
}

export interface MonthlySummary {
  employee_id: string;
  employee_code: string;
  year: number;
  month: number;
  present_days: number;
  absent_days: number;
  half_days: number;
  leave_days: number;
  late_count: number;
  total_work_hours: number;
  total_overtime_hours: number;
}

// ─── Payroll ──────────────────────────────────────────────────────────────────

export interface PayrollRun {
  id: string;
  title: string;
  year: number;
  month: number;
  status: "DRAFT" | "PROCESSING" | "COMPLETED" | "APPROVED" | "PAID" | "CANCELLED";
  total_gross: number;
  total_deductions: number;
  total_net: number;
  employee_count: number;
  processed_by_name: string | null;
}

export interface Payslip {
  id: string;
  payroll_run: string;
  employee_name: string;
  employee_code: string;
  base_salary: number;
  gross_salary: number;
  total_deductions: number;
  total_tax: number;
  net_salary: number;
  working_days: number;
  present_days: number;
  absent_days: number;
  overtime_hours: number;
  overtime_pay: number;
  line_items: PayslipLineItem[];
  payroll_run_month: number;
  payroll_run_year: number;
  created_at: string;
}

export interface PayslipLineItem {
  id: string;
  component_name: string;
  component_type: "EARNING" | "DEDUCTION" | "TAX";
  amount: number;
}

// ─── Leave ────────────────────────────────────────────────────────────────────

export interface LeaveRequest {
  id: string;
  employee: string;
  employee_name: string;
  leave_type: string;
  leave_type_name: string;
  start_date: string;
  end_date: string;
  total_days: number;
  reason: string;
  status: "PENDING" | "MANAGER_APPROVED" | "APPROVED" | "REJECTED" | "CANCELLED";
  reviewed_by_name: string | null;
  review_date: string | null;
  review_remarks: string | null;
}

// ─── Notifications ────────────────────────────────────────────────────────────

export interface Notification {
  id: string;
  title: string;
  message: string;
  is_read: boolean;
  link: string | null;
  created_at: string;
}

// ─── API Response ─────────────────────────────────────────────────────────────

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiError {
  success: false;
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
  };
}
