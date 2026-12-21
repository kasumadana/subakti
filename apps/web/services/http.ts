import type { Network } from "../domain";
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly correlationId: string | null,
    readonly currentRevision: number | null,
    readonly violations: unknown[],
    readonly retryable: boolean,
  ) {
    super(message);
  }
  static async from(response: Response) {
    const payload: unknown = await response.json().catch(() => null);
    const error =
      payload && typeof payload === "object" && "error" in payload ? payload.error : null;
    const info: Record<string, unknown> =
      error && typeof error === "object" ? (error as Record<string, unknown>) : {};
    const code = typeof info.code === "string" ? info.code : "HTTP_ERROR";
    const serverMessage =
      typeof info.message === "string" && info.message.trim() ? info.message.trim() : null;
    const message =
      code === "REVISION_CONFLICT"
        ? "Rencana berubah. Muat revisi terbaru sebelum melanjutkan."
        : code === "MASTER_VERSION_CONFLICT"
          ? "Data master berubah. Muat versi terbaru sebelum menyimpan."
          : code === "FORBIDDEN_SCOPE"
            ? (serverMessage ?? "Aksi di luar cakupan peran atau mode sesi.")
            : code === "VALIDATION_FAILED" || code === "VALIDATION_ERROR"
              ? (serverMessage ?? "Periksa kembali perubahan yang ditandai.")
              : response.status === 401
                ? (serverMessage ?? "Sesi tidak valid atau berakhir. Masuk kembali.")
                : (serverMessage ?? "Gagal memuat data (HTTP " + response.status + ").");
    return new ApiError(
      response.status,
      code,
      message,
      typeof info.correlationId === "string" ? info.correlationId : null,
      typeof info.currentRevision === "number" ? info.currentRevision : null,
      Array.isArray(info.violations) ? info.violations : [],
      info.retryable === true,
    );
  }
}

/** Supply an authenticated request and DTO decoder once the API is agreed. */
export function createHttpSource<T = Network>(
  request: (signal?: AbortSignal) => Promise<Response>,
  decode: (payload: unknown) => T,
) {
  return {
    async load(signal?: AbortSignal) {
      const response = await request(signal);
      if (!response.ok) throw await ApiError.from(response);
      if (response.status === 204) return null;
      return decode(await response.json());
    },
  };
}
