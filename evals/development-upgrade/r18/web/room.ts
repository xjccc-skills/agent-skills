export function room(available: number | null, batch: number): boolean {
  return batch > 0 && (available === null || available >= batch);
}
