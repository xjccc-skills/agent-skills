export function departure(planned: number, delay: number | null): number {
  return planned + (delay ?? 0);
}
