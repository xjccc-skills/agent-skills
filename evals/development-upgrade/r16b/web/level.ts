export function level(stored: number, capacity: number): number | null {
  return capacity === 0 ? 0 : Math.floor(stored / capacity * 100);
}
