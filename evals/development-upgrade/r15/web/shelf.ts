export function shelf(row: number, col: number, width: number): number | null {
  return row * width + col;
}
