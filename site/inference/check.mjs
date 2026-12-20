import { load, adapterURL } from "../public/v6/runtime.mjs";
import { createReadStream } from "node:fs";
import { Readable } from "node:stream";
const classify = await load(
  async (name) =>
    name === adapterURL
      ? fetch(name)
      : new Response(
          Readable.toWeb(
            createReadStream(
              name.startsWith("https:") ? process.argv[2] : "public" + name,
              { highWaterMark: 1024 * 1024 },
            ),
          ),
        ),
  () => {},
);
for (const message of process.argv.slice(3))
  console.log(message, classify(message));
