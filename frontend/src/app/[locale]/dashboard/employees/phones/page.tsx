"use client";

import { UsersSection } from "@/components/users/users-section";
import { EditGate } from "@/components/auth/edit-gate";
import { DevicesTab } from "@/components/organization/devices-tab";

export default function EmployeePhonesPage() {
  return <UsersSection name="employeePhones"><EditGate edit="users.devices.manage"><DevicesTab /></EditGate></UsersSection>;
}
