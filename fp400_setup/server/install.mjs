import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash } from 'node:crypto';

export const DOMAIN = 'aqara_fp400';
export async function filesBelow(root) {
  const files = [];
  for (const entry of await fs.readdir(root, { withFileTypes: true })) {
    if (entry.isSymbolicLink() || (!entry.isDirectory() && !entry.isFile())) throw new Error('unsafe_path');
    if (entry.isDirectory()) {
      for (const child of await filesBelow(path.join(root, entry.name))) files.push(path.join(entry.name, child));
    } else files.push(entry.name);
  }
  return files.sort();
}
export async function digestTree(root) {
  const hash = createHash('sha256');
  for (const file of await filesBelow(root)) {
    // HA creates bytecode at runtime; it is not part of the release identity.
    if (file.split(path.sep).includes('__pycache__') || file.endsWith('.pyc')) continue;
    hash.update(file.split(path.sep).join('/') + '\0');
    hash.update(await fs.readFile(path.join(root, file)));
    hash.update('\0');
  }
  return hash.digest('hex');
}
async function exists(file) {
  try { await fs.lstat(file); return true; } catch (error) { if (error.code === 'ENOENT') return false; throw error; }
}
async function safeDirectory(directory) {
  const stat = await fs.lstat(directory);
  if (!stat.isDirectory() || stat.isSymbolicLink()) throw new Error('unsafe_path');
  if (await fs.realpath(directory) !== path.resolve(directory)) throw new Error('unsafe_path');
}

// Unknown/non-release versions are deliberately not ordered: never guess when
// deciding whether replacing a user's integration could be a downgrade.
export function compareVersions(a, b) {
  const parse = value => typeof value === 'string' && /^\d+\.\d+\.\d+$/.test(value)
    ? value.split('.').map(Number) : null;
  const left = parse(a), right = parse(b);
  if (!left || !right || [...left, ...right].some(n => !Number.isSafeInteger(n))) return null;
  for (let i = 0; i < 3; i++) if (left[i] !== right[i]) return left[i] > right[i] ? 1 : -1;
  return 0;
}
async function version(root) {
  try {
    const file = path.join(root, 'manifest.json');
    const stat = await fs.lstat(file);
    if (!stat.isFile() || stat.isSymbolicLink()) throw new Error('unsafe_path');
    const value = JSON.parse(await fs.readFile(file, 'utf8')).version;
    return typeof value === 'string' && value.length <= 80 ? value : null;
  } catch (error) {
    if (error.message === 'unsafe_path') throw error;
    if (error.code === 'ENOENT' || error instanceof SyntaxError) return null;
    throw error;
  }
}

export class Installer {
  constructor(configRoot, sourceRoot) {
    this.configRoot = configRoot;
    this.sourceRoot = sourceRoot;
    this.target = path.join(configRoot, 'custom_components', DOMAIN);
  }
  async status() {
    await safeDirectory(this.configRoot);
    if (await exists(path.dirname(this.target))) await safeDirectory(path.dirname(this.target));
    const present = await exists(this.target);
    if (present) await safeDirectory(this.target);
    const installed = present && await digestTree(this.target) === await digestTree(this.sourceRoot);
    const bundledVersion = await version(this.sourceRoot);
    const installedVersion = present ? await version(this.target) : null;
    const comparison = compareVersions(installedVersion, bundledVersion);
    const relation = !present ? 'absent' : installed ? 'same' : comparison === null ? 'unknown'
      : comparison > 0 ? 'newer' : comparison < 0 ? 'older' : 'different';
    return { installed, existing: present, installedVersion, bundledVersion, availableVersion: null,
      relation, canInstall: false,
      backupDirectory: '/config/fp400-sicherungen' };
  }
  async install() { throw new Error('integration_install_disabled'); }
}
