import { create } from 'zustand';

interface FilterState {
  department: string | null;
  date: string | null;
  employeeName: string;
  setDepartment: (dept: string | null) => void;
  setDate: (date: string | null) => void;
  setEmployeeName: (name: string) => void;
  resetFilters: () => void;
}

export const useFilterStore = create<FilterState>((set) => ({
  department: null,
  date: null,
  employeeName: '',
  setDepartment: (department) => set({ department }),
  setDate: (date) => set({ date }),
  setEmployeeName: (employeeName) => set({ employeeName }),
  resetFilters: () => set({ department: null, date: null, employeeName: '' }),
}));
