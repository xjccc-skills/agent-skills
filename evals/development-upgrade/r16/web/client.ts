import { startPage } from "./startPage";
import { endPage } from "./endPage";
import { allow } from "./allow";
import { left } from "./left";
import { progress } from "./progress";
import { display } from "./display";

type WindowArgs = {saved: number | null, pages: number};
type Request =
  | ({op: "startPage"} & WindowArgs)
  | {op: "endPage", first: number, pages: number, width: number}
  | ({op: "window", width: number} & WindowArgs)
  | {op: "allow", current: boolean, copies: number, blocked: boolean}
  | {op: "display", index: number, count: number}
  | {op: "left" | "progress" | "player", total: number, played: number};

export function respond(x: Request) {
  switch (x.op) {
    case "startPage": return startPage(x.saved, x.pages);
    case "endPage": return endPage(x.first, x.pages, x.width);
    case "window": {
      const first = startPage(x.saved, x.pages);
      return {first, last: endPage(first, x.pages, x.width)};
    }
    case "allow": return {borrow: allow(x.current, x.copies, x.blocked)};
    case "display": return {chapter: display(x.index, x.count)};
    case "left": return left(x.total, x.played);
    case "progress": return progress(x.total, x.played);
    case "player": return {remaining: left(x.total, x.played), percent: progress(x.total, x.played)};
    default: throw new Error("unknown reader action");
  }
}
