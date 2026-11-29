// kit/ztd-charts.js, kit/charts.json, kit/ZTD-CHARTS-NOTICE.md 를 다시 만든다.
//   npm ci && node build.mjs
import { build } from "esbuild";
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import * as spec from "ztd-charts/spec";

const here = dirname(fileURLToPath(import.meta.url));
const kit = join(here, "..", "..", "marketplace", "plugins", "excel-desk", "kit");
const require = createRequire(import.meta.url);
const pkg = (name) => JSON.parse(readFileSync(join(here, "node_modules", name, "package.json"), "utf8"));
const versions = { "ztd-charts": pkg("ztd-charts").version, react: pkg("react").version, "react-dom": pkg("react-dom").version, scheduler: pkg("scheduler").version };

const banner = `/*! excel-desk chart bundle. ztd-charts ${versions["ztd-charts"]} (MIT, Copyright (c) 2026 Junhan2), ` +
  `react ${versions.react}, react-dom ${versions["react-dom"]}, scheduler ${versions.scheduler} (MIT, Copyright (c) Facebook, Inc. and its affiliates). ` +
  `Map data: Natural Earth, US Census Bureau, geoBoundaries (public domain), packaged by world-atlas and us-atlas (ISC, Copyright 2013-2019 Michael Bostock). ` +
  `Full texts: ZTD-CHARTS-NOTICE.md. Built by scripts/build-charts/build.mjs. Do not edit. */`;

await build({
  entryPoints: [join(here, "entry.js")],
  bundle: true,
  minify: true,
  format: "iife",
  target: "es2019",
  legalComments: "none",
  define: { "process.env.NODE_ENV": '"production"', __ZTD_VERSION__: JSON.stringify(versions["ztd-charts"]) },
  banner: { js: banner },
  outfile: join(kit, "ztd-charts.js"),
});
const bundle = readFileSync(join(kit, "ztd-charts.js"), "utf8");
if (/<\/script/i.test(bundle)) throw new Error("the bundle contains </script and cannot be inlined into the exported dashboard");

// desk.py 가 Node 없이 차트 종류와 자리(채널), 옵션 이름을 확인할 때 읽는 목록. 예시 자료는 뺀다.
const option = (o) => {
  const out = { name: o.name, type: o.type, description: o.description };
  if (o.enum) out.enum = o.enum;
  if (o.default !== undefined) out.default = o.default;
  return out;
};
const catalog = {
  library: "ztd-charts",
  version: versions["ztd-charts"],
  homepage: "https://github.com/Junhan2/ztd-charts",
  groups: spec.GROUPS.map((g) => ({ id: g.id, name: g.ko })),
  levels: spec.LEVELS.map((l) => ({ id: l.id, name: l.ko })),
  aliases: spec.TYPE_ALIASES,
  common: spec.commonOptionsIn("ko").map(option),
  charts: spec.chartsIn("ko").map((d) => ({
    type: d.type, name: d.name, group: d.group, level: d.level, summary: d.summary, useWhen: d.useWhen, avoidWhen: d.avoidWhen,
    encoding: d.encoding.map((c) => ({ name: c.name, type: c.type, required: !!c.required, multi: !!c.multi, description: c.description })),
    options: d.options.map(option),
  })),
};
if (catalog.charts.length !== 47) throw new Error("expected 47 charts, got " + catalog.charts.length);
writeFileSync(join(kit, "charts.json"), JSON.stringify(catalog, null, 1) + "\n");

const text = (name, file) => readFileSync(join(here, "node_modules", name, file), "utf8").trim();
const notice = `# 차트 묶음에 들어 있는 것

\`ztd-charts.js\`는 아래 패키지를 파일 하나로 묶은 것이다. \`scripts/build-charts/build.mjs\`가 만든다. 직접 고치지 않는다.

| 패키지 | 버전 | 라이선스 |
|---|---|---|
| [ztd-charts](https://github.com/Junhan2/ztd-charts) | ${versions["ztd-charts"]} | MIT |
| react | ${versions.react} | MIT |
| react-dom | ${versions["react-dom"]} | MIT |
| scheduler | ${versions.scheduler} | MIT |

\`charts.json\`은 ztd-charts의 차트 목록(종류, 이름, 자리, 옵션)을 옮긴 것이다.

## ztd-charts

\`\`\`
${text("ztd-charts", "LICENSE")}
\`\`\`

${text("ztd-charts", "NOTICE.md").replace(/^# /, "### ")}

## react, react-dom, scheduler

\`\`\`
${text("react", "LICENSE")}
\`\`\`
`;
writeFileSync(join(kit, "ZTD-CHARTS-NOTICE.md"), notice);
console.log(`ztd-charts.js ${(bundle.length / 1024).toFixed(0)}KB, charts.json ${catalog.charts.length} charts, versions ${JSON.stringify(versions)}`);
