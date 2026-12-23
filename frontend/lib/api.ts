// API client for the MediConnect AI FastAPI backend.
// Calls go through the Next.js rewrite proxy (/api/* -> FastAPI).
// Types mirror backend/app/schemas/*.py and route response models exactly.

const TOKEN_KEY = "mc_access_token";
const REFRESH_KEY = "mc_refresh_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}
export function setTokens(access: string, refresh?: string) {
  window.localStorage.setItem(TOKEN_KEY, access);
  if (refresh) window.localStorage.setItem(REFRESH_KEY, refresh);
  window.dispatchEvent(new Event("mc-auth-changed"));
}
export function clearTokens() {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
  window.dispatchEvent(new Event("mc-auth-changed"));
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((options.headers as Record<string, string>) ?? {}),
  };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let res: Response;
  try {
    res = await fetch(path, { ...options, headers });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check that the backend is running, then try again.");
  }
  if (!res.ok) {
    let detail = res.statusText || "Request failed";
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail))
        detail = body.detail.map((d: { msg?: string }) => d.msg ?? "Invalid input").join("; ");
    } catch { /* keep statusText */ }
    if (res.status === 401 && token) {
      clearTokens();
      throw new ApiError(401, "Session expired — please log in again.");
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export type Role = "patient" | "doctor" | "hospital_staff" | "super_admin";

export interface UserRead {
  id: string; email: string; full_name: string;
  phone: string | null; role: Role; is_active: boolean; created_at: string;
}
export interface TokenPair { access_token: string; refresh_token: string; token_type: string; }
export interface HospitalRead {
  id: string; name: string; city: string; area: string | null;
  address: string | null; contact_phone: string | null;
  contact_email: string | null; approval_status: string; created_at: string;
}
export interface SpecialtyRead { id: string; name: string; description: string | null; is_active: boolean; }
export interface DoctorRead {
  id: string; user_id: string; hospital_id: string; full_name: string;
  qualification_text: string | null; years_experience: number | null;
  consultation_fee: number | null; room_number: string | null; bio: string | null;
  is_verified: boolean; approval_status: string;
  specialties: { id: string; name: string; is_primary: boolean }[];
}
export interface SlotRead {
  id: string; doctor_id: string; hospital_id: string;
  slot_date: string; start_time: string; end_time: string; status: string;
}
export interface AppointmentRead {
  id: string; patient_id: string; doctor_id: string; hospital_id: string;
  time_slot_id: string; status: string; booked_by: string;
  reason_note: string | null; reference_code: string; booked_at: string;
  cancelled_at: string | null; cancellation_reason: string | null;
  doctor_name: string | null; hospital_name: string | null;
  slot_date: string | null; slot_start_time: string | null; slot_end_time: string | null;
}
export interface SuggestedDoctor {
  doctor_id: string; full_name: string; specialty: string;
  open_slots_next_7d: number; consultation_fee: number | null;
}
export interface AnalysisResponse {
  primary_specialty: string | null; alternate_specialty: string | null;
  confidence: string; emergency_flag: boolean; emergency_reason: string | null;
  red_flag_symptoms: string[]; rationale: string; followup_questions: string[];
  mode: string; guidance: string; suggested_doctors: SuggestedDoctor[];
}
export interface RagAnswer {
  answer: string;
  citations: { source_label: string; document_title: string; similarity?: number }[];
  scope_guard: string;
}

function qs(params: Record<string, string | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) q.set(k, v);
  const s = q.toString();
  return s ? `?${s}` : "";
}

export const api = {
  register: (body: { email: string; password: string; full_name: string; phone?: string | null }) =>
    request<UserRead>("/api/v1/auth/register", { method: "POST", body: JSON.stringify(body) /* backend always creates a patient account */ }),
  login: async (email: string, password: string) => {
    const data = await request<TokenPair>("/api/v1/auth/login", {
      method: "POST", body: JSON.stringify({ email, password }),
    });
    setTokens(data.access_token, data.refresh_token);
    return data;
  },
  me: () => request<UserRead>("/api/v1/auth/me"),
  logout: () => clearTokens(),

  listHospitals: (p: { city?: string; area?: string; specialty_id?: string } = {}) =>
    request<HospitalRead[]>(`/api/v1/hospitals${qs(p)}`),
  getHospital: (id: string) => request<HospitalRead>(`/api/v1/hospitals/${id}`),
  listSpecialties: () => request<SpecialtyRead[]>("/api/v1/specialties"),

  listDoctors: (p: { hospital_id?: string; specialty_id?: string; city?: string } = {}) =>
    request<DoctorRead[]>(`/api/v1/doctors${qs(p)}`),
  getDoctor: (id: string) => request<DoctorRead>(`/api/v1/doctors/${id}`),

  analyzeSymptoms: (text: string) =>
    request<AnalysisResponse>(`/api/v1/symptoms/analyze?text=${encodeURIComponent(text)}`, { method: "POST" }),

  listSlots: (doctorId: string, day: string) =>
    request<SlotRead[]>(`/api/v1/appointments/slots?doctor_id=${encodeURIComponent(doctorId)}&day=${encodeURIComponent(day)}`),
  book: (timeSlotId: string, reasonNote?: string) =>
    request<AppointmentRead>("/api/v1/appointments", {
      method: "POST",
      body: JSON.stringify({ time_slot_id: timeSlotId, reason_note: reasonNote?.trim() ? reasonNote.trim() : null }),
    }),
  cancel: (appointmentId: string, reason?: string) =>
    request<AppointmentRead>(`/api/v1/appointments/${appointmentId}/cancel`, {
      method: "POST", body: JSON.stringify({ reason: reason?.trim() ? reason.trim() : null }),
    }),
  myAppointments: () => request<AppointmentRead[]>("/api/v1/appointments"),

  ask: (question: string) =>
    request<RagAnswer>("/api/v1/knowledge/ask", { method: "POST", body: JSON.stringify({ question }) }),
};

export function errorMessage(e: unknown): string {
  return e instanceof Error ? e.message : "Something went wrong. Please try again.";
}
export function isAuthError(e: unknown): boolean {
  return e instanceof ApiError && e.status === 401;
}
