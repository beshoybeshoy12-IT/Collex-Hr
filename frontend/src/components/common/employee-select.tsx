"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Select } from "@/components/ui/form";
import { employeeService } from "@/services/employees";

/** Active employees, for forms where HR acts on someone's behalf. */
export function EmployeeSelect({ value, onChange, required }: { value: string; onChange: (id: string) => void; required?: boolean }) {
  const t = useTranslations("App");
  const { data } = useQuery({
    queryKey: ["employees", "picker"],
    queryFn: () => employeeService.getEmployees({ page_size: 500, ordering: "user__first_name" }),
  });
  return (
    <Select required={required} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{t("selectEmployee")}</option>
      {data?.results.map((e) => (
        <option key={e.id} value={e.id}>
          {e.full_name} · {e.employee_code}
        </option>
      ))}
    </Select>
  );
}
