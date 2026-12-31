import { fresh } from "./fresh";
import { level } from "./level";
import { low } from "./low";
import { badge } from "./badge";
import { accept } from "./accept";
import { visible } from "./visible";

type Sample = number | null;
type Age = {age: Sample, ttl: number};
type Cell = {stored: number, capacity: number};
type Stamp = {validData: boolean, incoming: number, current: number};
type Request =
  | {op: "race", older: Stamp & {sample: Sample}, latest: Stamp & {sample: Sample}, previous: Sample}
  | ({op: "fresh"} & Age) | ({op: "level"} & Cell) | ({op: "panel"} & Age & Cell)
  | {op: "low", freshData: boolean, percent: Sample}
  | {op: "badge", exported: number, target: number}
  | ({op: "accept"} & Stamp)
  | {op: "visible", accepted: boolean, incomingValue: Sample, previous: Sample}
  | ({op: "update", sample: Sample, previous: Sample} & Stamp);

export async function applyReading(reply: Promise<Stamp & {sample: Sample}>, state: {seq: number, value: Sample}) {
  const x = await reply;
  const accepted = accept(x.validData, x.incoming, state.seq);
  state.value = visible(accepted, x.sample, state.value);
  if (accepted) state.seq = x.incoming;
  return [x.validData, accepted, state.value];
}

export async function respond(x: Request) {
  switch (x.op) {
    case "race": return race(x.older, x.latest, x.previous);
    case "fresh": return fresh(x.age, x.ttl);
    case "level": return level(x.stored, x.capacity);
    case "low": return low(x.freshData, x.percent);
    case "panel": {
      const ok = fresh(x.age, x.ttl);
      const percent = level(x.stored, x.capacity);
      return [ok, percent, low(ok, percent)];
    }
    case "badge": return badge(x.exported, x.target);
    case "accept": return accept(x.validData, x.incoming, x.current);
    case "visible": return visible(x.accepted, x.incomingValue, x.previous);
    case "update": return applyReading(Promise.resolve(x), {seq: x.current, value: x.previous});
    default: throw new Error("unknown operation");
  }
}

// Resolve the older request only after a newer response has updated the same state.
export async function race(older: Stamp & {sample: Sample}, latest: Stamp & {sample: Sample}, previous: Sample) {
  const state = {seq: older.current, value: previous};
  let finish!: (x: typeof older) => void;
  const delayed = new Promise<typeof older>(resolve => { finish = resolve; });
  const pending = applyReading(delayed, state);
  const first = await applyReading(Promise.resolve(latest), state);
  finish(older);
  return [first, await pending, state.seq];
}
