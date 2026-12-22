export type Lang = "en" | "hi" | "mr";
export type QType = "mcq" | "true_false" | "fill_blank" | "match" | "short_answer" | "long_answer";
export interface Card {
  number: number | null; marks: number | null; type: QType | null; question: string;
  options: { label: string; text: string }[]; pairs: { left: string; right: string }[]; answer: string | null;
}
export type Field = keyof Card;
export type Flags = Partial<Record<Field, string>>;
export interface Draft { transcript: string; card: Card; flags: Flags }
export interface Question { id: string; card: Card; transcript: string }
export interface PaperInfo { title: string; subject: string; language: Lang; total_marks: number; mix: Partial<Record<QType, number>> }
export interface Paper extends PaperInfo {
  id: string; count: number; created_at: string; questions: Question[];
  checks: { marks: number; warnings: string[]; mix: { type: QType; want: number; have: number }[] };
}
export interface Me { id: string; username: string; is_admin: boolean }

export const LANGS: Record<Lang, string> = { en: "English", hi: "Hindi", mr: "Marathi" };
export const TYPES: Record<QType, string> = {
  mcq: "Multiple choice", true_false: "True or false", fill_blank: "Fill in the blank",
  match: "Match the pairs", short_answer: "Short answer", long_answer: "Long answer",
};
export const EMPTY: Card = { number: null, marks: null, type: null, question: "", options: [], pairs: [], answer: null };

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch("/api" + path, {
      method,
      headers: body && !(body instanceof FormData) ? { "Content-Type": "application/json" } : undefined,
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("The server can't be reached. Check your internet connection and try again.", 0);
  }
  if (r.status === 401 && path !== "/login" && path !== "/me") window.dispatchEvent(new Event("signed-out"));
  if (r.status === 204) return undefined as T;
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const d = data?.detail;
    const text = typeof d === "string" ? d
      : d?.problems ? `${d.message} ${d.problems.map((p: string) => p[0].toUpperCase() + p.slice(1) + ".").join(" ")}`
      : Array.isArray(d) ? d.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join(". ")
      : `Something went wrong on the server (${r.status}). Try again.`;
    throw new ApiError(text, r.status);
  }
  return data as T;
}
