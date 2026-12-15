import type { Network } from "../domain";
import type { NetworkSource } from "./contracts";

/** Supply an authenticated request and DTO decoder once the API is agreed. */
export function createHttpSource(
  request: (signal?: AbortSignal) => Promise<Response>,
  decode: (payload: unknown) => Network,
): NetworkSource {
  return {
    async load(signal) {
      const response = await request(signal);
      if (!response.ok) throw new Error(`Gagal memuat jaringan (HTTP ${response.status}).`);
      if (response.status === 204) return null;
      return decode(await response.json());
    },
  };
}
