import { night } from "./night";
import { resume } from "./resume";
import { badge } from "./badge";

type Request =
  | {op: "night", minute: number}
  | {op: "resume", saved: number | null, queued: number | null, synced: boolean, deleted: boolean}
  | {op: "badge", ready: number, demand: number};

export function respond(x: Request) {
  switch (x.op) {
    case "night": return {afterHours: night(x.minute)};
    case "resume": return {station: resume(x.saved, x.queued, x.synced, x.deleted)};
    case "badge": return {canRent: badge(x.ready, x.demand)};
    default: throw new Error("unsupported operation");
  }
}
