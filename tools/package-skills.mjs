#!/usr/bin/env node
// Packages each skills/<name>/ directory into <name>.skill at the repo root.
//
//   node tools/package-skills.mjs           rebuild every archive
//   node tools/package-skills.mjs --check   exit 1 if any archive is stale,
//                                           missing, or has no skill dir
//
// A .skill file is a plain zip whose single top-level folder is the skill
// directory. Output is deterministic (sorted entries, fixed timestamps, no
// compression), so the same input always produces the same bytes and
// --check is a straight byte comparison. No dependencies, Node 18+.

import { readdirSync, readFileSync, writeFileSync, statSync, existsSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SKILLS_DIR = join(ROOT, "skills");
const IGNORE = new Set([".DS_Store", "__pycache__", "Thumbs.db"]);
const IGNORE_EXT = [".pyc", ".pyo"];

// DOS date/time for 1980-01-01 00:00, the zip format's epoch.
const DOS_TIME = 0;
const DOS_DATE = (0 << 9) | (1 << 5) | 1;

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(buf) {
  let c = 0xffffffff;
  for (const byte of buf) c = CRC_TABLE[(c ^ byte) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

// Returns [{ name, data|null, mode }] for the skill dir and everything in it,
// sorted, with zip-style forward-slash names and a trailing "/" on dirs.
function collect(skillName) {
  const entries = [];
  const walk = (dir) => {
    const rel = relative(SKILLS_DIR, dir).split(sep).join("/");
    entries.push({ name: `${rel}/`, data: null, mode: 0o40755 });
    for (const item of readdirSync(dir).sort()) {
      if (IGNORE.has(item) || IGNORE_EXT.some((ext) => item.endsWith(ext))) continue;
      const full = join(dir, item);
      const st = statSync(full);
      if (st.isDirectory()) walk(full);
      else if (st.isFile()) {
        entries.push({
          name: `${rel}/${item}`,
          data: readFileSync(full),
          mode: st.mode & 0o111 ? 0o100755 : 0o100644,
        });
      }
    }
  };
  walk(join(SKILLS_DIR, skillName));
  return entries.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
}

function buildZip(entries) {
  const locals = [];
  const centrals = [];
  let offset = 0;

  for (const { name, data, mode } of entries) {
    const nameBuf = Buffer.from(name, "utf8");
    const body = data ?? Buffer.alloc(0);
    const crc = crc32(body);

    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(10, 4); // version needed
    local.writeUInt16LE(0x0800, 6); // UTF-8 names
    local.writeUInt16LE(0, 8); // stored
    local.writeUInt16LE(DOS_TIME, 10);
    local.writeUInt16LE(DOS_DATE, 12);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(body.length, 18);
    local.writeUInt32LE(body.length, 22);
    local.writeUInt16LE(nameBuf.length, 26);
    local.writeUInt16LE(0, 28);
    locals.push(local, nameBuf, body);

    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0);
    central.writeUInt16LE((3 << 8) | 20, 4); // made by: Unix, zip 2.0
    central.writeUInt16LE(10, 6);
    central.writeUInt16LE(0x0800, 8);
    central.writeUInt16LE(0, 10);
    central.writeUInt16LE(DOS_TIME, 12);
    central.writeUInt16LE(DOS_DATE, 14);
    central.writeUInt32LE(crc, 16);
    central.writeUInt32LE(body.length, 20);
    central.writeUInt32LE(body.length, 24);
    central.writeUInt16LE(nameBuf.length, 28);
    central.writeUInt16LE(0, 30); // extra
    central.writeUInt16LE(0, 32); // comment
    central.writeUInt16LE(0, 34); // disk
    central.writeUInt16LE(0, 36); // internal attrs
    central.writeUInt32LE(((mode << 16) | (data ? 0 : 0x10)) >>> 0, 38);
    central.writeUInt32LE(offset, 42);
    centrals.push(central, nameBuf);

    offset += local.length + nameBuf.length + body.length;
  }

  const centralBuf = Buffer.concat(centrals);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(entries.length, 8);
  end.writeUInt16LE(entries.length, 10);
  end.writeUInt32LE(centralBuf.length, 12);
  end.writeUInt32LE(offset, 16);

  return Buffer.concat([...locals, centralBuf, end]);
}

function main() {
  const check = process.argv.includes("--check");
  const skills = readdirSync(SKILLS_DIR)
    .filter((d) => existsSync(join(SKILLS_DIR, d, "SKILL.md")))
    .sort();
  const problems = [];

  for (const skill of skills) {
    const out = join(ROOT, `${skill}.skill`);
    const zip = buildZip(collect(skill));
    const current = existsSync(out) ? readFileSync(out) : null;

    if (check) {
      if (!current) problems.push(`${skill}.skill is missing`);
      else if (!current.equals(zip)) problems.push(`${skill}.skill is out of date with skills/${skill}/`);
      else console.log(`ok       ${skill}.skill`);
    } else if (current?.equals(zip)) {
      console.log(`unchanged ${skill}.skill`);
    } else {
      writeFileSync(out, zip);
      console.log(`wrote     ${skill}.skill`);
    }
  }

  const orphans = readdirSync(ROOT)
    .filter((f) => f.endsWith(".skill") && !skills.includes(f.slice(0, -".skill".length)));
  for (const f of orphans) problems.push(`${f} has no matching skills/ directory`);

  if (problems.length) {
    for (const p of problems) console.error(`error    ${p}`);
    if (check) console.error("\nRun `npm run package-skills` and commit the result.");
    process.exit(1);
  }
}

main();
