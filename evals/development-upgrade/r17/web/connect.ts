export function connect(slack: number | null, canceled: boolean): boolean {
  return !canceled && slack !== null && slack >= 0;
}
