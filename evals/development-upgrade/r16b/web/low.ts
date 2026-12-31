export function low(freshData: boolean, percent: number | null): boolean {
  return percent !== null && percent <= 20;
}
