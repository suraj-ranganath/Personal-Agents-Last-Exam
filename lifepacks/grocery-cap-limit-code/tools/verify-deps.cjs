#!/usr/bin/env node
'use strict';
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const packageRoot = path.resolve(__dirname, '..');

function hashes(dir) {
  const found = {};
  function walk(relative) {
    for (const entry of fs.readdirSync(path.join(dir, relative), { withFileTypes: true })) {
      const name = path.posix.join(relative, entry.name);
      if (entry.isDirectory()) walk(name);
      else if (entry.isFile()) {
        found[name] = crypto.createHash('sha256').update(fs.readFileSync(path.join(dir, name))).digest('hex');
      } else {
        throw new Error('Unsupported dependency file: ' + name);
      }
    }
  }
  walk('');
  return found;
}

const [dir, lockFile] = process.argv.slice(2).filter(arg => arg !== '--write');
const lockPath = lockFile || path.join(packageRoot, 'deps.lock.json');
const lock = JSON.parse(fs.readFileSync(lockPath, 'utf8'));
const manifest = require('../manifest.json');
const apps = dir ? [path.basename(path.resolve(dir))] : ['keelcard', 'freshcart'];
for (const app of apps) {
  const pin = lock[app];
  const dep = manifest.dependencies.find(row => row.kind === 'app' && row.id === app);
  if (!dep || pin?.app_id !== app || pin.revision !== dep.revision || pin.source !== dep.source ||
      !/^[a-f0-9]{40}$/.test(pin.revision)) throw new Error(app + ': inconsistent pin');
  const source = dir || path.join(packageRoot, '.deps', app);
  const info = JSON.parse(fs.readFileSync(path.join(source, 'app.json'), 'utf8'));
  if (info.app_id !== app || info.version !== dep.version) throw new Error(app + ': incorrect App identity');
  const found = hashes(source);
  const count = Object.keys(found).length;
  if (process.argv.includes('--write')) {
    pin.files = found;
    pin.file_count = count;
    continue;
  }
  for (const rel of new Set([...Object.keys(pin.files), ...Object.keys(found)])) {
    if (found[rel] !== pin.files[rel]) throw new Error(app + ': mismatch ' + rel);
  }
  if (count !== pin.file_count) throw new Error(app + ': incorrect file count');
  console.log('verified ' + count + ' ' + app + ' files');
}
if (process.argv.includes('--write')) fs.writeFileSync(lockPath, JSON.stringify(lock, null, 2) + '\n');
