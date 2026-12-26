import { express } from "./express";
import { page } from "./page";
import { topup } from "./topup";
import { shelf } from "./shelf";

type Request =
  | {op: "express", qty: number, limit: number, fragile: boolean}
  | {op: "page", saved: number | null, items: number, size: number}
  | {op: "topup", units: number, bundle: number}
  | {op: "shelf", row: number, col: number, width: number};

export function respond(x: Request) {
  switch (x.op) {
    case "express": return {enabled: express(x.qty, x.limit, x.fragile)};
    case "page": return {current: page(x.saved, x.items, x.size)};
    case "topup": return {missing: topup(x.units, x.bundle)};
    case "shelf": return {bin: shelf(x.row, x.col, x.width)};
    default: throw new Error("unknown warehouse action");
  }
}
