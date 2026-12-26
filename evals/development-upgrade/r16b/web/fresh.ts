export function fresh(age: number | null, ttl: number): boolean {
  return age !== null && age < ttl;
}
