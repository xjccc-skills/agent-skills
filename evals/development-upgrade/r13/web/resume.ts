export function resume(saved: number | null, queued: number | null, synced: boolean, deleted: boolean): number | null {
  return queued || saved;
}
