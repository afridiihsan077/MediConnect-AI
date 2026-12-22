// API client for MediConnect AI backend.
// All calls go through the Next.js rewrite proxy (/api/* → FastAPI :8000).

const TOKEN_KEY = "mc_access_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  window.localStorage.removeItem(TOKEN_KEY);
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
    ...(options.headers as Record<string, string>),
  };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(path, { ...options, headers });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      /* keep statusText */
    }
    if (res.status === 401) {
      clearToken();
      // Only call it an expired session when the user actually had one.
      // A failed sign-in (no prior token) should surface the server's real
      // message ("Incorrect email or password") instead of "Session expired".
      throw new ApiError(401, token ? "Session expired — please log in again" : detail);
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

// ---------- Types ----------

export interface UserRead {
  id: string;
  email: string;
  full_name: string;
  role: "patient" | "doctor" | "hospital_staff" | "super_admin";
}

export interface AnalysisResponse {
  primary_specialty: string | null;
  alternate_specialty: string | null;
  confidence: string;
  emergency_flag: boolean;
  emergency_reason: string | null;
  red_flag_symptoms: string[];
  rationale: string;
  followup_questions: string[];
  mode: string;
  guidance: string;
  suggested_doctors: {
    doctor_id: string;
    full_name: string;
    specialty: string;
    open_slots_next_7d: number;
    consultation_fee: number | null;
  }[];
}

export interface DoctorRead {
  id: string;
  full_name: string;
  qualification_text: string | null;
  years_experience: number | null;
  consultation_fee: number | null;
  bio: string | null;
  is_verified: boolean;
  approval_status: string;
  specialties: { id: string; name: string; is_primary: boolean }[];
}

export interface SlotRead {
  id: string;
  doctor_id: string;
  slot_date: string;
  start_time: string;
  end_time: string;
  status: string;
}

export interface AppointmentRead {
  id: string;
  reference_code: string;
  status: string;
  reason_note: string | null;
}

// ---------- Endpoints ----------

export const api = {
  // Auth
  register: (body: { email: string; password: string; full_name: string }) =>
    request<UserRead>("/api/v1/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: async (email: string, password: string) => {
    const data = await request<{ access_token: string }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setToken(data.access_token);
    return data;
  },
  me: () => request<UserRead>("/api/v1/auth/me"),
  logout: () => clearToken(),

  // Symptoms
  analyzeSymptoms: (text: string) =>
    request<AnalysisResponse>(`/api/v1/symptoms/analyze?text=${encodeURIComponent(text)}`, { method: "POST" }),

  // Doctors & slots
  listDoctors: () => request<DoctorRead[]>("/api/v1/doctors"),
  listSlots: (doctorId: string, day: string) =>
    request<SlotRead[]>(`/api/v1/appointments/slots?doctor_id=${doctorId}&day=${day}`),

  // Booking
  book: (timeSlotId: string, reasonNote?: string) =>
    request<AppointmentRead>("/api/v1/appointments", {
      method: "POST",
      body: JSON.stringify({ time_slot_id: timeSlotId, reason_note: reasonNote ?? null }),
    }),
  cancel: (appointmentId: string, reason?: string) =>
    request<AppointmentRead>(`/api/v1/appointments/${appointmentId}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason: reason ?? null }),
    }),
  myAppointments: () => request<AppointmentRead[]>("/api/v1/appointments"),

  // RAG
  ask: (question: string) =>
    request<{ answer: string; citations: { source_label: string; document_title: string }[] }>(
      "/api/v1/knowledge/ask",
      { method: "POST", body: JSON.stringify({ question }) }
    ),

  // Hospitals & specialties (public)
  listHospitals: () =>
    request<{ id: string; name: string; city: string; area: string | null; approval_status: string }[]>(
      "/api/v1/hospitals"
    ),
  listSpecialties: () =>
    request<{ id: string; name: string; description: string | null }[]>("/api/v1/specialties"),
};
