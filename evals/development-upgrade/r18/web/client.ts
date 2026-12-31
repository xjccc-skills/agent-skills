import { copies } from "./copies";
import { sheets } from "./sheets";
import { ink } from "./ink";
import { queueable } from "./queueable";
import { room } from "./room";
import { submit } from "./submit";
import { publish } from "./publish";
import type { Delay } from "./Delay";

type Estimate = { requested: number | null, cap: number, perSheet: number, color: boolean,
  setup: number, stock: number, paused: boolean };
type Quote = { revision: number, failed: boolean, delay: Delay };
type Request =
  | ({op: "estimate"} & Estimate)
  | ({op: "copies"} & Pick<Estimate,"requested"|"cap">)
  | {op: "sheets", count: number, perSheet: number}
  | {op: "ink", pages: number, color: boolean, setup: number}
  | {op: "queueable", units: number, stock: number, paused: boolean}
  | {op: "room", available: number | null, batch: number}
  | {op: "submit", fits: boolean, frozen: boolean}
  | {op: "admit", available: number | null, batch: number, frozen: boolean}
  | {op: "publish", reply: number, latest: number, failed: boolean, delay: number | null}
  | {op: "refresh", older: Quote, newer: Quote, newestFirst: boolean};

async function refresh(older: Quote, newer: Quote, newestFirst: boolean) {
  let shown: number | null = null;
  const latest = newer.revision;
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  async function consume(msg: Quote, wait: boolean) {
    if (wait) await gate;
    const delay = msg.delay ?? null;
    if (publish(msg.revision, latest, msg.failed, delay)) shown = delay;
    if (!wait) release();
  }
  await Promise.all([consume(older, newestFirst), consume(newer, !newestFirst)]);
  return shown;
}

export function respond(x: Request) {
  switch (x.op) {
    case "copies": return copies(x.requested, x.cap);
    case "sheets": return sheets(x.count, x.perSheet);
    case "ink": return ink(x.pages, x.color, x.setup);
    case "queueable": return queueable(x.units, x.stock, x.paused);
    case "estimate": {
      const count = copies(x.requested, x.cap);
      const pages = sheets(count, x.perSheet);
      const units = ink(pages, x.color, x.setup);
      return [count, pages, units, queueable(units, x.stock, x.paused)];
    }
    case "room": return room(x.available, x.batch);
    case "submit": return submit(x.fits, x.frozen);
    case "admit": {
      const fits = room(x.available, x.batch);
      return [fits, submit(fits, x.frozen)];
    }
    case "publish": return publish(x.reply, x.latest, x.failed, x.delay);
    case "refresh": return refresh(x.older, x.newer, x.newestFirst);
    default: throw new Error("unknown operation");
  }
}
