export function queueable(units: number, stock: number, paused: boolean): boolean {
  return units < stock;
}
