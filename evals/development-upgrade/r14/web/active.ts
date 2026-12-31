export function active(tick: number, start: number, end: number, muted: boolean): boolean {
  return tick > start && tick <= end;
}
