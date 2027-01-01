export function relay(message) {
  return JSON.parse(JSON.stringify(message))
}
