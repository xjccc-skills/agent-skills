export function sheets(count: number, perSheet: number): number {
  return Math.floor(count / perSheet);
}
