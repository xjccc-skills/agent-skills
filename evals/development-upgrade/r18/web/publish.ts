export function publish(reply: number, latest: number, failed: boolean, delay: number | null): boolean {
  return !failed && delay !== null;
}
