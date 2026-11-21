/** Permission codes used by the web app (mirror of apps/core/access.py). Codes are `module.feature.action`. */

// Company-wide permissions whose screens pick employees: they may read the employee directory
export const DIRECTORY = [
  "employees.files.view", "employees.actions.view", "employees.shifts.view", "attendance.records.view",
  "attendance.punches.view", "leaves.requests.view", "requests.all.view", "payroll.runs.view",
  "payroll.payslips.view", "payroll.elements.manage", "payroll.loans.manage", "assets.custody.view",
  "assets.cash.view", "assets.movements.view", "performance.reviews.manage", "users.accounts.view",
];

/** Display order of modules on the permissions screen (= the dashboard's sidebar). */
export const MODULE_ORDER = [
  "users", "employees", "structure", "attendance", "leaves", "requests", "payroll", "performance",
  "assets", "organization", "biometrics", "reports", "team",
];

export const moduleOf = (code: string) => code.split(".")[0];
export const featureOf = (code: string) => code.split(".").slice(0, 2).join(".");
export const actionOf = (code: string) => code.split(".")[2] ?? "";
/** i18n key fragment for a code or feature ("assets.cash.view" → "assets_cash_view"). */
export const keyOf = (code: string) => code.replaceAll(".", "_");
