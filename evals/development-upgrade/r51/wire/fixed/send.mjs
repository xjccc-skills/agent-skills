export function pack(ms) {
  const tickMs = 250
  if (!Number.isInteger(ms) || ms < 0 || ms > 60000 || ms % tickMs !== 0) {
    throw new RangeError('Expected 0 to 60000 milliseconds in steps of 250')
  }
  return { delayTicks: ms / tickMs }
}
