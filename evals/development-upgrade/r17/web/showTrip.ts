export function showTrip(boardable: boolean, free: number, group: number | null): boolean {
  return boardable && free > (group || 1);
}
