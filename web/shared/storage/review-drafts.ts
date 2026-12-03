import type { ReviewInput } from "@/features/personal/interfaces/personal";

const prefix = "ratefreak:review-draft:v1:";
let generation = 0;
export interface ReviewDraft extends ReviewInput { baseRevision: string | null; }

// Revoking existing writers prevents a concealed form or late write from
// recreating private storage after an identity transition.
export function retainReviewDrafts(accountId: string | null): boolean {
  generation++;
  try {
    const keep = accountId === null ? null : `${prefix}${encodeURIComponent(accountId)}:`;
    const storage = window.localStorage;
    for (const key of Object.keys(storage)) {
      if (key.startsWith(prefix) && (!keep || !key.startsWith(keep))) storage.removeItem(key);
    }
    return true;
  } catch { return false; }
}

export function openReviewDraft(accountId: string, mediaId: string) {
  const lease = generation;
  const key = `${prefix}${encodeURIComponent(accountId)}:${encodeURIComponent(mediaId)}`;
  let snapshot: string | null | undefined;
  return {
    read(): { draft: ReviewDraft | null; available: boolean } {
      if (lease !== generation) return { draft: null, available: false };
      try {
        const raw = window.localStorage.getItem(key);
        snapshot = raw;
        if (!raw) return { draft: null, available: true };
        let value;
        try { value = JSON.parse(raw); } catch { /* Discard malformed storage below. */ }
        if (value?.version === 1 && typeof value.body === "string" && value.body.length <= 10000 &&
          typeof value.isSpoiler === "boolean" && (value.baseRevision === null || typeof value.baseRevision === "string")) {
          return { draft: { body: value.body, isSpoiler: value.isSpoiler, baseRevision: value.baseRevision }, available: true };
        }
        window.localStorage.removeItem(key);
        snapshot = null;
        return { draft: null, available: true };
      } catch { return { draft: null, available: false }; }
    },
    save(input: ReviewInput, baseRevision: string | null): boolean {
      if (lease !== generation || input.body.length > 10000) return false;
      try {
        const current = window.localStorage.getItem(key);
        if (snapshot !== undefined && current !== snapshot) return false;
        const next = JSON.stringify({ version: 1, body: input.body, isSpoiler: input.isSpoiler, baseRevision });
        window.localStorage.setItem(key, next);
        snapshot = next;
        return true;
      } catch { return false; }
    },
    clear(): boolean {
      if (lease !== generation) return false;
      try {
        const current = window.localStorage.getItem(key);
        if (snapshot !== undefined && current !== snapshot) return false;
        window.localStorage.removeItem(key); snapshot = null; return true;
      } catch { return false; }
    },
  };
}
