import { create } from "zustand";
import { api } from "@/lib/axios";
import { Student } from "@/types";

interface StudentState {
  student: Student | null;
  students: Student[];
  loading: boolean;
  error: string;

  /** The signed-in student's own profile. */
  fetchMyStudent: () => Promise<void>;
  fetchStudentById: (studentId: string) => Promise<void>;
  fetchStudentsByClassId: (classId: string) => Promise<void>;
  updateStudent: (data: Partial<Student>) => Promise<boolean>;

  reset: () => void;
}

const initial = { student: null, students: [] as Student[], loading: false, error: "" };

export const useStudentStore = create<StudentState>((set) => ({
  ...initial,

  fetchMyStudent: async () => {
    set({ loading: true, error: "" });
    try {
      const res = await api.get("/api/v1/students/me");
      set({ student: res.data });
    } catch {
      set({ error: "Failed to load student" });
    } finally {
      set({ loading: false });
    }
  },

  fetchStudentById: async (studentId) => {
    set({ loading: true, error: "" });
    try {
      const res = await api.get(`/api/v1/students/${studentId}`);
      set({ student: res.data });
    } catch {
      set({ error: "Failed to load student" });
    } finally {
      set({ loading: false });
    }
  },

  fetchStudentsByClassId: async (classId) => {
    set({ loading: true, error: "" });
    try {
      // Class rosters live under the class resource (scoped by the backend).
      const res = await api.get(`/api/v1/classes/${classId}/students`);
      set({ students: Array.isArray(res.data) ? res.data : [] });
    } catch {
      set({ error: "Failed to load students" });
    } finally {
      set({ loading: false });
    }
  },

  updateStudent: async (data) => {
    set({ loading: true, error: "" });
    try {
      const res = await api.put("/api/v1/students/me", data);
      set({ student: res.data });
      return true;
    } catch {
      set({ error: "Failed to update student" });
      return false;
    } finally {
      set({ loading: false });
    }
  },

  reset: () => set(initial),
}));
