// dist/index.html の軽い検品（CI用・依存なし）。
// ビルドは成功したが中身が壊れている（プレースホルダ残り・JS構文エラー等）を検知する。
import { readFileSync } from "node:fs";
import vm from "node:vm";

const TITLE = "JEPX 0.01円コマ数カウンター";
const PLACEHOLDER = "__JEPX_DATA_JSON__";
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const EXPECTED_SERIES = 10;

const problems = [];
const html = readFileSync("dist/index.html", "utf-8");

if (!html.includes(`<title>${TITLE}</title>`)) problems.push("title が想定と違う");
if (html.includes(PLACEHOLDER)) problems.push("データのプレースホルダが残っている");

const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
if (scripts.length !== 1) {
  problems.push(`インラインscriptが1つでない（${scripts.length}個）`);
} else {
  const js = scripts[0];
  const dataLine = js.split("\n").find((line) => line.startsWith("var DATA = "));
  if (!dataLine) {
    problems.push("var DATA = ... の行が無い");
  } else {
    try {
      const data = JSON.parse(dataLine.slice("var DATA = ".length).replace(/;$/, ""));
      if (!Array.isArray(data.days) || data.days.length === 0) problems.push("DATA.days が空");
      if (!Array.isArray(data.areas) || data.areas.length !== EXPECTED_SERIES) {
        problems.push(`DATA.areas が ${EXPECTED_SERIES} 系列でない`);
      }
      for (const key of ["first_date", "last_date"]) {
        if (typeof data[key] !== "string" || !DATE_PATTERN.test(data[key])) {
          problems.push(`DATA.${key} が不正`);
        }
      }
      // 全行の形式・数値範囲を確認（0 <= 0.01円コマ数 <= 有効コマ数 <= 48）
      let badRow = null;
      for (const row of Array.isArray(data.days) ? data.days : []) {
        const okLength = Array.isArray(row) && row.length === 1 + 2 * EXPECTED_SERIES;
        const okValues =
          okLength &&
          DATE_PATTERN.test(String(row[0])) &&
          Array.from({ length: EXPECTED_SERIES }, (_, i) => i).every((i) => {
            const count = row[1 + i];
            const valid = row[1 + EXPECTED_SERIES + i];
            return Number.isInteger(count) && Number.isInteger(valid) && count >= 0 && count <= valid && valid <= 48;
          });
        if (!okValues) {
          badRow = row;
          break;
        }
      }
      if (badRow !== null) problems.push(`DATA.days に不正な行がある: ${JSON.stringify(badRow).slice(0, 80)}`);
    } catch (error) {
      problems.push(`DATA のJSONが壊れている: ${error.message}`);
    }
  }
  try {
    new vm.Script(js, { filename: "dist/index.html:inline.js" });
  } catch (error) {
    problems.push(`インラインJSの構文エラー: ${error.message}`);
  }
}

if (problems.length > 0) {
  console.error("dist/index.html check failed:\n - " + problems.join("\n - "));
  process.exit(1);
}
console.log("dist/index.html check ok");
