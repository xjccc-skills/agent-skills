import { respond } from "./client";

declare const process: {argv: string[], stdout: {write(text: string): void}};

const items: unknown = JSON.parse(process.argv[2]);
if (!Array.isArray(items)) throw new Error("expected a batch");
Promise.all(items.map(respond)).then(rows => process.stdout.write(JSON.stringify(rows)));
