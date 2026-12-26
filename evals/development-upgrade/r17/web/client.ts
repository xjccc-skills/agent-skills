import { departure } from "./departure";
import { waitTime } from "./waitTime";
import { soon } from "./soon";
import { showTrip } from "./showTrip";
import { connect } from "./connect";
import { platform } from "./platform";

type Optional = number | null;
type Schedule = {planned: number, delay: Optional};
type Offer = {boardable: boolean, free: number, group: Optional};
type Link = {slack: Optional, canceled: boolean};
type Request =
  | ({op: "departure"} & Schedule)
  | {op: "waitTime", departureSec: number, now: number}
  | {op: "soon", minutes: number, canceled: boolean}
  | ({op: "board", now: number, canceled: boolean} & Schedule)
  | ({op: "showTrip"} & Offer)
  | ({op: "connect"} & Link)
  | {op: "platform", possible: boolean, bay: Optional}
  | ({op: "change", bay: Optional} & Link);

export function respond(x: Request) {
  switch (x.op) {
    case "departure": return departure(x.planned, x.delay);
    case "waitTime": return waitTime(x.departureSec, x.now);
    case "soon": return soon(x.minutes, x.canceled);
    case "board": {
      const at = departure(x.planned, x.delay);
      const minutes = waitTime(at, x.now);
      return [at, minutes, soon(minutes, x.canceled)];
    }
    case "showTrip": return showTrip(x.boardable, x.free, x.group);
    case "connect": return connect(x.slack, x.canceled);
    case "platform": return platform(x.possible, x.bay);
    case "change": {
      const possible = connect(x.slack, x.canceled);
      return [x.slack, possible, platform(possible, x.bay)];
    }
    default: throw new Error("unknown transit operation");
  }
}
