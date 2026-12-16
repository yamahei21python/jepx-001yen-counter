// site/（index.html・style.css・app.js）と data.json から dist/index.html を作る（Vercelビルド用）。
// 出力は配信を単純にするため単一HTML（CSS・JS・データをインライン化）。
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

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
  let badRows = 0;
  for (const row of data.days) {
    if (!Array.isArray(row) || row.length !== expectedLength) {
      problems.push(`days の行長が ${expectedLength} でない: ${JSON.stringify(row).slice(0, 60)}`);
      return problems;
    }
    const [day, ...values] = row;
    if (typeof day !== "string" || !DATE_PATTERN.test(day)) {
      problems.push(`days の日付が不正: ${JSON.stringify(day)}`);
      return problems;
    }
    for (let i = 0; i < series; i += 1) {
      const count = values[i];
      const valid = values[series + i];
      if (!Number.isInteger(count) || !Number.isInteger(valid) || count < 0 || count > valid || valid > 48) {
        badRows += 1;
        break;
      }
    }
  }
  if (badRows > 0) {
    problems.push(`コマ数が不正な日が ${badRows} 日（0 <= 0.01円コマ数 <= 有効コマ数 <= 48 を満たさない）`);
  }
  if (data.days[0][0] !== data.first_date) problems.push("days 先頭と first_date が不一致");
  if (data.days[data.days.length - 1][0] !== data.last_date) problems.push("days 末尾と last_date が不一致");
  return problems;
}

const dataText = read("data.json");
const data = JSON.parse(dataText); // 壊れたJSONならビルドを落とす
const problems = validateData(data);
if (problems.length > 0) {
  throw new Error(`data.json: ${problems.join(" / ")}`);
}
if (/<\/script/i.test(dataText)) {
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
// OGP画像はビルド成果物として配信（未配置ならビルドを落とす）
if (!existsSync("site/ogp.png")) throw new Error("site/ogp.png が無い");
copyFileSync("site/ogp.png", "dist/ogp.png");
console.log(`built dist/index.html (${data.first_date}..${data.last_date}, ${data.days.length} days)`);
