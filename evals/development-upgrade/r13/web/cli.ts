import { respond } from "./client";

declare const process: {argv: string[], stdout: {write(text: string): void}};

const items: unknown = JSON.parse(process.argv[2]);
if (!Array.isArray(items)) throw new Error("expected a batch");
process.stdout.write(JSON.stringify(items.map(respond)));
