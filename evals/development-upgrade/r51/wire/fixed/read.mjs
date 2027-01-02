export function unpack(message) {
  if (message === null || typeof message !== 'object' || Array.isArray(message)) {
    throw new RangeError('Expected a JSON object')
  }

  const keys = Object.keys(message)
  if (keys.length !== 1 || keys[0] !== 'delayTicks') {
    throw new RangeError('Expected only the delayTicks field')
  }

  const { delayTicks } = message
  if (!Number.isInteger(delayTicks) || delayTicks < 0 || delayTicks > 240) {
    throw new RangeError('delayTicks must be an integer from 0 to 240')
  }

  return delayTicks * 250
}
