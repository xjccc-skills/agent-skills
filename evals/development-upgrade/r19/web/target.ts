export function target(request: number | null, capacity: number): number {
  return request || capacity;
}
