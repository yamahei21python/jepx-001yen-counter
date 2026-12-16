// template.html に data.json を埋め込んで dist/index.html を作る（Vercelビルド用）。
import { readFileSync, writeFileSync, mkdirSync, copyFileSync } from "node:fs";

const template = readFileSync("template.html", "utf-8");
const dataText = readFileSync("data.json", "utf-8");
const data = JSON.parse(dataText); // 壊れたJSONならビルドを落とす
if (!Array.isArray(data.days) || data.days.length === 0) {
  throw new Error("data.json: days が空");
}
const placeholder = "__JEPX_DATA_JSON__";
if (template.split(placeholder).length !== 2) {
  throw new Error("template.html: プレースホルダがちょうど1つでない");
}
mkdirSync("dist", { recursive: true });
writeFileSync("dist/index.html", template.replace(placeholder, dataText));
copyFileSync("data.json", "dist/data.json");
console.log(`built dist/index.html (${data.first_date}..${data.last_date}, ${data.days.length} days)`);
