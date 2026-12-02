// helper fetch ke backend, semua fitur pakai ini
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: string };

export async function api<T>(path: string, init?: RequestInit): Promise<ApiResult<T>> {
  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
    return (await res.json()) as ApiResult<T>;
  } catch {
    return { ok: false, error: "backend tidak bisa dihubungi" };
  }
}
