// The publisher index's listing rules for this host's declaration, read offline.
//
//   node scripts/check_declaration.mjs [docs]      (docs/ by default)
//
// typedstandards.org lists a host after its publisher check passes (npstorey/typedstandards,
// apps/web/src/lib/publisher-check.ts at 9a95add, rules 2 to 6). That check fetches the
// declaration from <origin>/.well-known/typed-host.json and the key registry the declaration
// names, and verifies the declaration with verify-core against that registry. This script reads
// the same two files from the served directory instead (records.json's `host` is the origin, and
// the registry is read at its URL's path), and verifies with the verify-core that host-core runs,
// with the network blocked. Rule 1 (a public name on no shared domain) and the fetches themselves
// need the live site and are not read here.
//
// It prints one line per rule, then the declaration's lifecycle status. It exits 0 when every rule
// passes (a withdrawn declaration passes: an index does not list it, and that is not a refusal),
// 1 when a rule fails, and 2 when a file cannot be read. It holds no key.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseStrictJson, validateRegistry, verifyLifecycleChain, verifyRecord } from '@typedstandards/verify-core';

const INDEX_ORIGIN = 'https://typedstandards.org';
const DECLARATION_PATH = '.well-known/typed-host.json';

const docs = process.argv[2] ?? 'docs';
const read = (path) => parseStrictJson(readFileSync(join(docs, path), 'utf8'));
const isObject = (v) => typeof v === 'object' && v !== null && !Array.isArray(v);

let declaration;
let index;
try {
  declaration = read(DECLARATION_PATH);
  index = read('records.json');
} catch (err) {
  console.log(`check_declaration: cannot read ${docs}: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(2);
}

const lines = [];
let failed = 0;
const rule = (ok, name, text) => {
  failed += ok ? 0 : 1;
  lines.push(`${ok ? 'ok  ' : 'FAIL'}  ${name.padEnd(8)} ${text}`);
  return ok;
};

const origin = String(index.host ?? '').replace(/\/$/, '');
const pkg = isObject(declaration.package) ? declaration.package : {};
rule(pkg.type === 'content/host/v1', 'type', `the package is ${String(pkg.type)}, a host's declaration`);
rule(pkg.hostIdentifier === origin, 'rule 2', `hostIdentifier ${String(pkg.hostIdentifier)}; served from ${origin}`);

// Rule 3: the registry the declaration names, on the declared origin, and the key active in it.
const registryUrl = declaration.trustRegistryUrl;
let registry;
if (rule(typeof registryUrl === 'string' && registryUrl !== '', 'rule 3', `the file names a key registry: ${String(registryUrl)}`)) {
  const url = new URL(registryUrl);
  rule(url.protocol === 'https:' && url.origin === origin, 'rule 3', `the registry is on the declared origin, over https`);
  rule(registryUrl === index.trustRegistryUrl, 'rule 3', `the registry is the one host-core serves (records.json trustRegistryUrl)`);
  try {
    registry = validateRegistry(read(decodeURIComponent(url.pathname).replace(/^\//, '')));
  } catch {
    registry = undefined;
  }
  rule(registry !== undefined, 'rule 3', `the registry is served at ${url.pathname} and validates`);
}

let status = 'unread';
if (registry !== undefined) {
  const signature = declaration.signature;
  const carried = Array.isArray(declaration.lifecycleAttestations) ? declaration.lifecycleAttestations : [];
  const lifecycle = verifyLifecycleChain([...carried], declaration.packageHash, pkg.signer?.identifier ?? '', {
    targetPublicKey: signature?.publicKey,
  });
  const blocked = async (url) => {
    throw new Error(`network blocked: ${url}`);
  };
  const result = await verifyRecord(
    { package: JSON.parse(JSON.stringify(pkg)), packageHash: declaration.packageHash, signature },
    { registry, registryProvenance: 'declared-url', fetch: blocked, lifecycleResolution: lifecycle },
  );
  const alarms = [
    result.envelopeIntegrity?.status !== 'verified' && `#1 ${result.envelopeIntegrity?.status}`,
    result.contentHash?.status === 'content_hash_mismatch' && '#4 content_hash_mismatch',
    result.signingKeyIdConsistency?.status === 'signingKeyId_mismatch' && '#6 signingKeyId_mismatch',
    ['signer_identity_mismatch', 'key_derived_mismatch'].includes(result.signerIdentity?.status) &&
      `#14 ${result.signerIdentity.status}`,
  ].filter(Boolean);
  rule(
    result.hasSigning === true && result.signatureValid === true && alarms.length === 0,
    'rule 3',
    `the signature verifies and no check reads alarm${alarms.length ? ` (${alarms.join(', ')})` : ''}`,
  );
  status = result.lifecycle.status;
  if (status === 'active') {
    rule(result.keyTrust?.status === 'active', 'rule 3', `check #5 reads the key ${String(result.keyTrust?.status)} in the registry`);
  }
  // Rule 5: neither is required; the CLI adds neither, so none is carried.
  const carriesLog = ['rekorEntryId', 'rekorInclusionProof', 'rekorEntryBody'].some((k) => declaration[k] != null);
  rule(result.hasTimestamp !== true && !carriesLog, 'rule 5', 'no timestamp and no transparency-log entry is carried');
}

// Rule 4: consent and a name.
rule(Array.isArray(pkg.listIn) && pkg.listIn.includes(INDEX_ORIGIN), 'rule 4', `listIn names ${INDEX_ORIGIN}`);
rule(typeof pkg.displayName === 'string' && pkg.displayName !== '', 'rule 4', `displayName ${JSON.stringify(pkg.displayName)}`);

for (const line of lines) console.log(line);
console.log(`status: ${status}${status === 'withdrawn' ? ' (rule 6: an index does not list a withdrawn host)' : ''}`);
console.log(failed === 0 ? 'declaration: every offline rule passes' : `declaration: FAILED, ${failed} rule(s)`);
process.exitCode = failed === 0 ? 0 : 1;
