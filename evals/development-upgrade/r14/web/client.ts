import { active } from "./active";
import { seek } from "./seek";
import { excess } from "./excess";
import { rotate } from "./rotate";

type Request =
  | {op: "active", tick: number, start: number, end: number, muted: boolean}
  | {op: "seek", mark: number | null, length: number, finished: boolean}
  | {op: "excess", seconds: number, cap: number | null}
  | {op: "rotate", index: number, offset: number, count: number};

export function respond(x: Request) {
  switch (x.op) {
    case "active": return {show: active(x.tick, x.start, x.end, x.muted)};
    case "seek": return {position: seek(x.mark, x.length, x.finished)};
    case "excess": return {over: excess(x.seconds, x.cap)};
    case "rotate": return {selected: rotate(x.index, x.offset, x.count)};
    default: throw new Error("unknown editor action");
  }
}
