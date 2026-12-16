import { build } from "esbuild";
import { copyFileSync } from "node:fs";
await build({
  entryPoints: ["app.tsx"],
  bundle: true,
  minify: true,
  outfile: "dist/app.js",
  define: { "process.env.NODE_ENV": '"production"' },
});
copyFileSync("index.html", "dist/index.html");
