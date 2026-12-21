import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { verifyOrInstallGuards } from "./guard-braces.mjs";

// The former braces advisory was withdrawn. No advisory is exempt, even if
// the local parser guard is installed.
export function assessAudit(report) {
  if (!report || report.error || report.auditReportVersion !== 2 || !report.vulnerabilities
      || typeof report.vulnerabilities !== "object" || Array.isArray(report.vulnerabilities)
      || !report.metadata?.vulnerabilities) throw new Error("Invalid/incomplete npm audit response");
  const names = Object.keys(report.vulnerabilities);
  if (report.metadata.vulnerabilities.total !== names.length) {
    throw new Error("Inconsistent npm audit totals");
  }
  if (names.length) throw new Error(`Dependency advisories: ${names.join(", ")}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  verifyOrInstallGuards();
  // npm supplies its actual CLI path to npm run, avoiding Windows shell quoting.
  if (!process.env.npm_execpath) throw new Error("Run this gate with npm run security:audit");
  const result = spawnSync(process.execPath, [process.env.npm_execpath, "audit", "--include=dev", "--json"], {
    cwd: fileURLToPath(new URL("../", import.meta.url)),
    encoding: "utf8", timeout: 120_000, maxBuffer: 8 * 1024 * 1024,
  });
  if (result.error || ![0, 1].includes(result.status)) throw result.error ?? new Error(result.stderr || "npm audit failed");
  const report = JSON.parse(result.stdout);
  assessAudit(report);
  if (result.status !== 0) throw new Error(result.stderr || "npm audit failed");
  console.log(JSON.stringify(report.metadata.vulnerabilities));
  console.log("No known advisories reported; installed braces guard verified.");
}
