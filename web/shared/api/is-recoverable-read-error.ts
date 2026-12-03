import { ApiError } from "./api-error";
/** Retain an already-authorized read only for connectivity and transient failures. */
export function isRecoverableReadError(error: unknown) {
  return error instanceof TypeError || error instanceof ApiError && (error.status === 0 || error.status === 408 || error.status === 429 || error.status >= 500);
}
