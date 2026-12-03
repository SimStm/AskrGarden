// Validate glTF/GLB files with the Khronos glTF-Validator; prints one JSON report per file.
// Usage: node scripts/validate-gltf.mjs file.glb [file2.gltf ...]
import fs from "node:fs";
import path from "node:path";
import validator from "gltf-validator";

const out = [];
for (const file of process.argv.slice(2)) {
  const data = new Uint8Array(fs.readFileSync(file));
  const report = await validator.validateBytes(data, {
    uri: path.basename(file),
    maxIssues: 50,
    externalResourceFunction: (uri) =>
      new Promise((resolve, reject) => {
        try {
          resolve(new Uint8Array(fs.readFileSync(path.join(path.dirname(file), decodeURIComponent(uri)))));
        } catch (e) {
          reject(e.toString());
        }
      }),
  });
  out.push({ file, errors: report.issues.numErrors, warnings: report.issues.numWarnings,
             messages: report.issues.messages.slice(0, 20) });
}
console.log(JSON.stringify(out));
