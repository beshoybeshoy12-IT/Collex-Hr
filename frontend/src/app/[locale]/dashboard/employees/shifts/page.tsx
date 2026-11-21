"use client";

import { UsersSection } from "@/components/users/users-section";
import { EditGate } from "@/components/auth/edit-gate";
import { ShiftSchedule } from "@/components/employees/shift-schedule";

export default function EmployeeShiftsPage() {
  return <UsersSection name="employeeShifts"><EditGate edit="employees.shifts.edit"><ShiftSchedule /></EditGate></UsersSection>;
}
