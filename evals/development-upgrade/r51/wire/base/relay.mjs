export function relay(message) {
  const copy = JSON.parse(JSON.stringify(message))
  return { delayTicks: copy.delayTicks || 4 }
}
