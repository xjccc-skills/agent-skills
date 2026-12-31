import { target } from "./target";
import { deficit } from "./deficit";
import { duration } from "./duration";
import { fits } from "./fits";

type Plan = {request: number | null, capacity: number, stored: number, rate: number,
  window: number, offline: boolean};
type Request =
  | ({op: "plan"} & Plan)
  | ({op: "target"} & Pick<Plan, "request" | "capacity">)
  | {op: "deficit", goal: number, stored: number}
  | {op: "duration", need: number, rate: number}
  | {op: "fits", minutes: number, window: number, offline: boolean};

export function respond(x: Request) {
  switch (x.op) {
    case "target": return target(x.request, x.capacity);
    case "deficit": return deficit(x.goal, x.stored);
    case "duration": return duration(x.need, x.rate);
    case "fits": return fits(x.minutes, x.window, x.offline);
    case "plan": {
      const goal = target(x.request, x.capacity);
      const need = deficit(goal, x.stored);
      const minutes = duration(need, x.rate);
      return [goal, need, minutes, fits(minutes, x.window, x.offline)];
    }
    default: throw new Error("unknown operation");
  }
}
