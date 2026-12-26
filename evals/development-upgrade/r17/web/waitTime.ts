export function waitTime(departureSec: number, now: number): number {
  return Math.floor((departureSec-now)/60);
}
