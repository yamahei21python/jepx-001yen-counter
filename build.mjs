// site/（index.html・style.css・app.js）と data.json から dist/index.html を作る（Vercelビルド用）。
// 出力は配信を単純にするため単一HTML（CSS・JS・データをインライン化）。
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

const EXPECTED_SERIES = 10;
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

function read(path) {
  return readFileSync(path, "utf-8");
}

function validateData(data) {
  const problems = [];
  if (!Array.isArray(data.days) || data.days.length === 0) {
    problems.push("days が空");
    return problems;
  }
  if (!Array.isArray(data.areas) || data.areas.length !== EXPECTED_SERIES) {
    problems.push(`areas が ${EXPECTED_SERIES} 系列でない`);
  }
  if (typeof data.first_date !== "string" || !DATE_PATTERN.test(data.first_date)) {
    problems.push("first_date が不正");
  }
  if (typeof data.last_date !== "string" || !DATE_PATTERN.test(data.last_date)) {
    problems.push("last_date が不正");
  }
  const series = Array.isArray(data.areas) ? data.areas.length : 0;
  const expectedLength = 1 + 2 * series;
  const badRow = data.days.find((row) => !Array.isArray(row) || row.length !== expectedLength);
  if (badRow) {
    problems.push(`days の行長が ${expectedLength} でない: ${JSON.stringify(badRow).slice(0, 60)}`);
  } else {
    if (data.days[0][0] !== data.first_date) problems.push("days 先頭と first_date が不一致");
    if (data.days[data.days.length - 1][0] !== data.last_date) problems.push("days 末尾と last_date が不一致");
  }
  return problems;
}

const dataText = read("data.json");
const data = JSON.parse(dataText); // 壊れたJSONならビルドを落とす
const problems = validateData(data);
if (problems.length > 0) {
  throw new Error(`data.json: ${problems.join(" / ")}`);
}
if (dataText.includes("</script")) {
  throw new Error("data.json: </script を含む（HTMLへ埋め込めない）");
}

const LINK_TAG = '<link rel="stylesheet" href="style.css">';
const SCRIPT_TAG = '<script src="app.js"></script>';
const PLACEHOLDER = "__JEPX_DATA_JSON__";

let html = read("site/index.html");
const css = read("site/style.css");
const js = read("site/app.js");

if (!html.includes(LINK_TAG)) throw new Error(`site/index.html: ${LINK_TAG} が無い`);
if (!html.includes(SCRIPT_TAG)) throw new Error(`site/index.html: ${SCRIPT_TAG} が無い`);
if (js.split(PLACEHOLDER).length !== 2) {
  throw new Error(`site/app.js: ${PLACEHOLDER} がちょうど1つでない`);
}

// 置換文字列ではなく関数で渡す（データ中の $ を置換パターンとして解釈させない）
html = html.replace(LINK_TAG, () => `<style>\n${css}</style>`);
html = html.replace(SCRIPT_TAG, () => `<script>\n${js.replace(PLACEHOLDER, () => dataText)}</script>`);

mkdirSync("dist", { recursive: true });
writeFileSync("dist/index.html", html);
copyFileSync("data.json", "dist/data.json");
console.log(`built dist/index.html (${data.first_date}..${data.last_date}, ${data.days.length} days)`);
