export function excess(seconds: number, cap: number | null): number {
  return seconds - (cap ?? 0);
}
