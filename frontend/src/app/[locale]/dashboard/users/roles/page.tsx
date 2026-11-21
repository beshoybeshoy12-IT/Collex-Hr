"use client";

import { UsersSection } from "@/components/users/users-section";
import { RolesTab } from "@/components/users/roles-tab";

export default function RolesPage() {
  return <UsersSection name="usersRoles"><RolesTab /></UsersSection>;
}
