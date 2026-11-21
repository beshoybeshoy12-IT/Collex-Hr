"use client";

import { EditGate } from "@/components/auth/edit-gate";
import { JobsPanel } from "@/components/organization/structure-tab";
import { UsersSection } from "@/components/users/users-section";

/** Job grades and the jobs inside each. */
export default function StructureGradesPage() {
  return <UsersSection name="structureGrades"><EditGate edit="structure.units.edit"><JobsPanel /></EditGate></UsersSection>;
}
