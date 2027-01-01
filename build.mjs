// Builds the website into dist/: the landing page, the live demo and the download.
import { cpSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { crc32, deflateRawSync } from "node:zlib";

const out = "dist";
rmSync(out, { recursive: true, force: true });
mkdirSync(out);
cpSync("site", out, { recursive: true });
cpSync("app/ui", join(out, "demo"), { recursive: true });
cpSync("screenshots/4-dark.png", join(out, "app-dark.png"));

// --- the download: everything needed to run the app on a PC ------------------
const walk = (p) => statSync(p).isDirectory()
  ? readdirSync(p).filter((n) => n !== "__pycache__").flatMap((n) => walk(`${p}/${n}`)) : [p];
const files = ["README.md", "Start Folder Studio.bat", "Restore all folders.bat", "app", "tests"].flatMap(walk);

const parts = [], index = [];
let at = 0;
for (const file of files) {
  let data = readFileSync(file);
  // Windows needs CRLF in .bat files, whatever Git did on the build machine.
  if (file.endsWith(".bat")) data = Buffer.from(data.toString().replace(/\r?\n/g, "\r\n"));
  const name = Buffer.from("folder-studio/" + file), body = deflateRawSync(data, { level: 9 });
  const head = Buffer.alloc(26);
  head.writeUInt16LE(20, 0); head.writeUInt16LE(0x800, 2); head.writeUInt16LE(8, 4);
  head.writeUInt16LE(0, 6); head.writeUInt16LE(0x5c21, 8); // 1 January 2026, so builds are repeatable
  head.writeUInt32LE(crc32(data), 10); head.writeUInt32LE(body.length, 14); head.writeUInt32LE(data.length, 18);
  head.writeUInt16LE(name.length, 22);
  parts.push(Buffer.from("PK\x03\x04", "latin1"), head, name, body);
  const tail = Buffer.alloc(14);
  tail.writeUInt32LE(at, 10);
  index.push(Buffer.from("PK\x01\x02\x14\x00", "latin1"), head, tail, name);
  at += 30 + name.length + body.length;
}
const list = Buffer.concat(index), end = Buffer.alloc(22);
end.write("PK\x05\x06", "latin1");
end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10);
end.writeUInt32LE(list.length, 12); end.writeUInt32LE(at, 16);
writeFileSync(join(out, "folder-studio.zip"), Buffer.concat([...parts, list, end]));
console.log(`Built ${out}/ with ${files.length} files in folder-studio.zip`);
