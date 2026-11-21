"use client";

import { EditGate } from "@/components/auth/edit-gate";
import { UnitsPanel } from "@/components/organization/structure-tab";
import { UsersSection } from "@/components/users/users-section";

/** Sectors, directorates and departments (needed before adding employees). */
export default function StructureUnitsPage() {
  return <UsersSection name="structureUnits"><EditGate edit="structure.units.edit"><UnitsPanel /></EditGate></UsersSection>;
}
