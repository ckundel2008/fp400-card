import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';

test('beta package is integration-only with a verified checksum and complete onboarding docs',async()=>{
  const name='FP400-Integration-Beta.zip';
  const bytes=await fs.readFile(`dist/${name}`);
  const sums=JSON.parse(await fs.readFile('dist/SHA256SUMS.json','utf8'));
  assert.equal(createHash('sha256').update(bytes).digest('hex'),sums[name]);
  const names=execFileSync('unzip',['-Z1',`dist/${name}`],{encoding:'utf8'}).trim().split('\n');
  assert.ok(names.includes('custom_components/aqara_fp400/guided_setup.py'));
  for(const name of ['ANLEITUNG.md','README.md','docs/setup-en.md','docs/migration.md','docs/setup-architecture.md'])assert.ok(names.includes(name),name);
  assert.ok(names.every(n=>!n.includes('..')&&!n.startsWith('/')&&!n.startsWith('fp400_setup/')&&!n.includes('__pycache__')&&!n.endsWith('.pyc')&&!n.startsWith('docs/history/')));
  assert.ok(!names.includes('repository.yaml'));
  const get=p=>execFileSync('unzip',['-p',`dist/${name}`,p],{encoding:'utf8'});
  assert.equal(JSON.parse(get('custom_components/aqara_fp400/manifest.json')).domain,'aqara_fp400');
  assert.equal(get('custom_components/aqara_fp400/guided_setup.py'),await fs.readFile('custom_components/aqara_fp400/guided_setup.py','utf8'));
});
