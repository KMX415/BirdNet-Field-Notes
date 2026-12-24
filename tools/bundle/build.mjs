// From this directory, run npm ci --ignore-scripts && node build.mjs <output directory>
import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
process.chdir(path.dirname(fileURLToPath(import.meta.url)));
const dir = path.resolve(process.argv[2] || "../../docs/vendor");
fs.mkdirSync(dir,{recursive:true});
const bundle = await build({
  entryPoints:["entry.js"],platform:"browser",format:"esm",target:"es2022",
  bundle:true, minify:true, sourcemap:false, write:false, metafile:true,
  legalComments:"none", define:{process:"undefined"},
  banner:{js:"/*! BirdNet Field Notes • Espressif esptool-js 0.7.1, pako 2.1.0, atob-lite 2.0.0, js-md5 0.8.3. Browser bundle; see LICENSES.txt. */"}
});
const js=bundle.outputFiles[0].text;
if(Object.values(bundle.metafile.outputs).some(o=>o.imports.length) || /sourceMappingURL|[A-Z]:\\|file:\/\/\/|\bfetch\(|\beval\(|\bimport\(/.test(js))throw Error("Unexpected source path or runtime dependency");
const read = name => fs.readFileSync("node_modules/"+name,"utf8").trim().replace(/\r\n/g,"\n");
const labels = [
  ["esptool-js","LICENSE","https://github.com/espressif/esptool-js"],
  ["pako","LICENSE","https://github.com/nodeca/pako"],
  ["atob-lite","LICENSE.md","https://github.com/hughsk/atob-lite"],
  ["js-md5","LICENSE.txt","https://github.com/emn178/js-md5"],
];
let notes = "BirdNet Field Notes browser installer\n\nBundled and minified with esbuild 0.25.12 for local browser use. No CDN imports.\n";
for(const [name,license,link] of labels) {
  const pkg=JSON.parse(read(name+"/package.json"));
  notes += "\n\n"+name+" "+pkg.version+"\n"+link+"\n\n"+read(name+"/"+license)+"\n";
  if(name==="esptool-js") notes += "\nCopyright (c) 2023 Espressif Systems (Shanghai) Co. Ltd.\n";
  if(name==="pako") notes += "\nBundled zlib components (transpiled/minified):\n"+read("pako/lib/zlib/deflate.js").split("\n\nconst {")[0].split("\n").slice(2).join("\n")+"\n";
}
fs.writeFileSync(path.join(dir,"esptool.js"),js);
fs.writeFileSync(path.join(dir,"LICENSES.txt"),notes.replace(/[ \t]+$/gm,""));
console.log(Object.values(bundle.metafile.outputs).map(o=>({exports:o.exports, imports:o.imports, bytes:o.bytes})));
console.log("SHA256",createHash("sha256").update(js).digest("hex"));
