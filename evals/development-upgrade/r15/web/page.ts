export function page(saved: number | null, items: number, size: number): number | null {
  return saved || 1;
}
