"use client";
import { useRef, useState, useSyncExternalStore } from "react";
import { IconPencil } from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/shared/api/api-error";
import type { ReviewFormProps } from "../interfaces/component-props";
import type { ReviewDetails } from "../interfaces/personal";
import { saveReview, getOwnReview, deletePersonal } from "../api/personal";
import { personalKeys } from "../hooks/use-personal";
import { usePersonalWrite } from "../hooks/use-personal-write";
import { PersonalError } from "./personal-error";
import { LoadingState } from "@/components/ui/loading-state";
import { openReviewDraft } from "@/shared/storage/review-drafts";
import styles from "./personal.module.css";
const subscribeHydration = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;
export function ReviewForm(props: ReviewFormProps) {
  // Browser storage is read only after hydration, keeping server HTML deterministic.
  const hydrated = useSyncExternalStore(subscribeHydration, clientSnapshot, serverSnapshot);
  return hydrated ? <ReviewEditor key={`${props.accountId}:${props.mediaId}`} {...props} /> : <LoadingState label="Preparing your review…" />;
}
function ReviewEditor({ accountId, mediaId, saved }: ReviewFormProps) {
  const input = useRef<HTMLTextAreaElement>(null);
  const [store] = useState(() => openReviewDraft(accountId, mediaId));
  const [initial] = useState(() => store.read());
  const [recovery, setRecovery] = useState(initial.draft);
  const [storageAvailable, setStorageAvailable] = useState(initial.available);
  const [hasDraft, setHasDraft] = useState(!!initial.draft);
  const [record, setRecord] = useState(saved);
  const [body, setBody] = useState(saved?.body ?? ""), [spoiler, setSpoiler] = useState(saved?.isSpoiler ?? false);
  const [conflict, setConflict] = useState(false), [existing, setExisting] = useState<ReviewDetails | null>(null);
  const [bodyError, setBodyError] = useState("");
  const [confirm, setConfirm] = useState(false), [message, setMessage] = useState("");
  const write = usePersonalWrite(); const keys = [personalKeys.review(accountId, mediaId), personalKeys.reviews(mediaId), ["review-discussion"], ["comments"]];
  const revision = record ? `${record.id}:${record.updatedAt}` : null;
  function clearDraft() {
    const cleared = store.clear();
    setStorageAvailable(cleared);
    if (cleared) { setHasDraft(false); setRecovery(null); }
    else setMessage("We couldn’t remove your draft from this device. Another tab may have newer edits, or browser storage may be unavailable. Reload to check your saved draft.");
    return cleared;
  }
  function editDraft(nextBody: string, nextSpoiler: boolean) {
    setBody(nextBody); setSpoiler(nextSpoiler); setMessage("");
    if (nextBody === (record?.body ?? "") && nextSpoiler === (record?.isSpoiler ?? false)) { clearDraft(); return; }
    setHasDraft(true);
    setStorageAvailable(store.save({ body: nextBody, isSpoiler: nextSpoiler }, revision));
  }
  return <form aria-label="Review" className={styles.form} onSubmit={event => {
    event.preventDefault(); setMessage(""); setBodyError("");
    if (!body.trim()) { setBodyError("Write a review before saving."); return; }
    if (conflict || recovery) return;
    void write.run(async signal => {
      try { return await saveReview(mediaId, { body: body.trim(), isSpoiler: spoiler }, record?.id, signal); }
      catch (error) {
        if (error instanceof ApiError && error.status === 409) {
          const current = await getOwnReview(mediaId, signal); signal.throwIfAborted(); setExisting(current); setConflict(true);
        }
        throw error;
      }
    }, keys).then(outcome => { if (outcome) { clearDraft(); setRecord(outcome.value); setBody(outcome.value.body); setSpoiler(outcome.value.isSpoiler); setMessage("Review saved."); } });
  }}><p className={styles.hint}>Review visibility follows this item. Keep personal information out of your review.</p><PersonalError error={write.error} />{bodyError && <p role="alert">{bodyError}</p>}
    {recovery && <div className={styles.recovery} role="region" aria-label="Review draft recovery"><p>An unfinished review is saved on this device. Restore it to continue, or discard it to continue without it.</p>
      {recovery.baseRevision !== revision && <p>Your saved review has changed since this draft was started. Restoring the draft only changes this editor; check it before saving.</p>}
      <div className={styles.actions}><Button variant="secondary" onClick={() => { setBody(recovery.body); setSpoiler(recovery.isSpoiler); setRecovery(null); setMessage("Draft restored. Check your review before saving."); requestAnimationFrame(() => input.current?.focus()); }}>Restore draft</Button><Button variant="secondary" onClick={() => { clearDraft(); requestAnimationFrame(() => input.current?.focus()); }}>Discard draft</Button></div></div>}
    {!storageAvailable ? <p role="status">We couldn’t save or update your draft on this device. Another tab may have newer edits, or browser storage may be unavailable. Keep this page open until you save your review.</p> : hasDraft && !recovery ? <p className={styles.hint}>Draft saved on this device. It hasn’t been published. Logging out or changing accounts clears it.</p> : <p className={styles.hint}>Unfinished edits are saved on this device until you save, discard, or log out.</p>}
    {conflict && <div role="status"><p>{existing ? "Load your saved review to edit it. Your draft is still below." : "An existing review is unavailable. Your draft is kept; it has not replaced that review."}</p>{existing && <Button variant="secondary" onClick={() => { clearDraft(); setRecord(existing); setBody(existing.body); setSpoiler(existing.isSpoiler); setConflict(false); write.clearError(); setMessage("Saved review loaded."); }}>Load saved review</Button>}</div>}
    <fieldset disabled={write.pending || !!recovery}><label htmlFor="review-body">Review text</label><textarea ref={input} id="review-body" required maxLength={10000} rows={7} value={body} onChange={e => editDraft(e.target.value, spoiler)} />
      <label className={styles.checkbox}><input type="checkbox" checked={spoiler} onChange={e => editDraft(body, e.target.checked)} />Contains spoilers</label>
      <div className={styles.actions}><Button type="submit" disabled={conflict}><IconPencil size={17} aria-hidden="true" />{write.pending ? "Saving…" : "Save review"}</Button>{hasDraft && !recovery && <Button variant="secondary" onClick={() => { if (clearDraft()) { setBody(record?.body ?? ""); setSpoiler(record?.isSpoiler ?? false); setBodyError(""); setMessage("Draft discarded."); } }}>Discard draft</Button>}{record && !confirm && <Button variant="secondary" onClick={() => setConfirm(true)}>Delete review</Button>}</div>
      {confirm && <div className={styles.confirm}><p>Delete your review? Your library and rating will stay.</p><Button variant="secondary" onClick={() => {
        void write.run(signal => deletePersonal(`reviews/${record!.id}`, signal), keys).then(outcome => { if (outcome) { clearDraft(); setRecord(null); setBody(""); setSpoiler(false); setConfirm(false); setMessage("Review deleted."); } });
      }}>Confirm deletion</Button><Button variant="secondary" onClick={() => setConfirm(false)}>Cancel</Button></div>}
    </fieldset>{message && <p role="status">{message}</p>}
  </form>;
}
