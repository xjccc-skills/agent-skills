export function visible(accepted: boolean, incomingValue: number | null, previous: number | null): number | null {
  return incomingValue || previous;
}
