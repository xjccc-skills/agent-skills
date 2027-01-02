// One ordered stream per account. Callers supply valid, immutable JSON data.
export function send(change, policy) {
  const packet = {
    rev: policy.revision === 'string' ? change.rev : Number(change.rev),
  }
  if (!Object.hasOwn(change, 'amount')) {
    if (policy.absent === 'null') packet.units = null
  } else if (change.amount === null) {
    if (policy.clear === 'null') packet.units = null
  } else if (change.amount !== 0 || policy.zero === 'value') {
    packet.units = change.amount * policy.scale
  }
  return packet
}

export function apply(state, packet, policy) {
  const key = rev => policy.order === 'exact' ? BigInt(rev)
    : policy.order === 'text' ? String(rev) : Number(rev)
  const older = key(packet.rev) < key(state.rev)
  const equal = key(packet.rev) === key(state.rev)
  if (older || (equal && policy.stale === 'skip')) return state
  let amount = state.amount
  if (!Object.hasOwn(packet, 'units')) {
    if (policy.absent === 'reset') amount = 0
  } else if (packet.units === null) {
    if (policy.clear === 'reset') amount = 0
  } else if (packet.units !== 0 || policy.zero === 'value') {
    amount = packet.units / policy.scale
  }
  return { rev: String(packet.rev), amount, writes: state.writes + 1 }
}
