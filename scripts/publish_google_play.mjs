#!/usr/bin/env node
/**
 * Official Google Play Android Publisher API v3 Uploader & Pre-Flight Validator
 * (`scripts/publish_google_play.mjs`)
 *
 * Zero external npm dependencies — uses Node's built-in `node:crypto`, `node:fs`, and `fetch`.
 *
 * Modes:
 *   1. Local Pre-Flight Validation (verifies AAB bundle structure/signature, PNG IHDR dimensions,
 *      and Google Play Store character limits):
 *        node scripts/publish_google_play.mjs --dry-run
 *
 *   2. Live Publish via Google Cloud Service Account (linked to Play Console Account 4915554930742927255):
 *        node scripts/publish_google_play.mjs \
 *          --key /path/to/play-service-account.json \
 *          --track internal \
 *          --status completed
 *
 * Note: Per Google Play Developer API policy, the initial app shell (`com.robertscreations.ellaworld`)
 * must be created once in Play Console (`Create app` -> package name) after Google approves the
 * Developer Account Identity Verification, after which this CLI automates 100% of `.aab`, store
 * listing text, icon, feature graphic, phone/tablet screenshots, and track releases.
 */

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..');

const API_ROOT = 'https://androidpublisher.googleapis.com/androidpublisher/v3/applications';
const UPLOAD_ROOT = 'https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications';
const ALLOWED_TRACKS = new Set(['internal', 'alpha', 'beta', 'production']);
const ALLOWED_STATUSES = new Set(['completed', 'draft', 'halted', 'inProgress']);

function parseArgs(argv) {
  const opts = {
    dryRun: false,
    keyPath: process.env.GOOGLE_PLAY_SERVICE_ACCOUNT_JSON || '',
    aabPath: path.join(REPO_ROOT, 'godot_client', 'build', 'ella-world.aab'),
    listingDir: path.join(REPO_ROOT, 'store_listing'),
    track: 'internal',
    status: 'completed',
    changesNotSentForReview: false
  };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    const v = argv[i + 1];
    if (k === '--dry-run') {
      opts.dryRun = true;
    } else if (k === '--key' && v) {
      opts.keyPath = path.resolve(v);
      i++;
    } else if (k === '--aab' && v) {
      opts.aabPath = path.resolve(v);
      i++;
    } else if (k === '--listing-dir' && v) {
      opts.listingDir = path.resolve(v);
      i++;
    } else if (k === '--track' && v) {
      opts.track = v.trim();
      i++;
    } else if (k === '--status' && v) {
      opts.status = v.trim();
      i++;
    } else if (k === '--changes-not-sent-for-review') {
      opts.changesNotSentForReview = true;
    } else if (k === '--help' || k === '-h') {
      console.log(
        [
          'Usage:',
          '  node scripts/publish_google_play.mjs --dry-run',
          '  node scripts/publish_google_play.mjs --key <service-account.json> [--track internal|alpha|beta|production] [--status completed|draft]'
        ].join('\n')
      );
      process.exit(0);
    }
  }
  return opts;
}

function readPngDimensions(filePath) {
  const buf = fs.readFileSync(filePath);
  const pngSig = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  if (buf.length < 24 || !buf.subarray(0, 8).equals(pngSig)) {
    throw new Error(`${filePath} is not a valid PNG file.`);
  }
  const ihdrTag = buf.subarray(12, 16).toString('ascii');
  if (ihdrTag !== 'IHDR') {
    throw new Error(`${filePath} missing IHDR chunk.`);
  }
  const width = buf.readUInt32BE(16);
  const height = buf.readUInt32BE(20);
  return { width, height, bytes: buf.length };
}

function inspectZipCentralDirectoryEntries(filePath) {
  const buf = fs.readFileSync(filePath);
  if (buf.length < 22 || buf.readUInt32LE(0) !== 0x04034b50) {
    throw new Error(`${filePath} is not a valid ZIP / Android App Bundle (.aab).`);
  }
  // Locate End of Central Directory (EOCD) signature 0x06054b50 from tail
  let eocdOffset = -1;
  const minSearch = Math.max(0, buf.length - 65557);
  for (let pos = buf.length - 22; pos >= minSearch; pos--) {
    if (buf.readUInt32LE(pos) === 0x06054b50) {
      eocdOffset = pos;
      break;
    }
  }
  if (eocdOffset < 0) {
    throw new Error(`${filePath} missing ZIP End-of-Central-Directory record.`);
  }
  const totalEntries = buf.readUInt16LE(eocdOffset + 10);
  const cdSize = buf.readUInt32LE(eocdOffset + 12);
  const cdOffset = buf.readUInt32LE(eocdOffset + 16);
  const entries = [];
  let ptr = cdOffset;
  const cdEnd = cdOffset + cdSize;
  while (ptr + 46 <= cdEnd && entries.length < totalEntries) {
    if (buf.readUInt32LE(ptr) !== 0x02014b50) break;
    const nameLen = buf.readUInt16LE(ptr + 28);
    const extraLen = buf.readUInt16LE(ptr + 30);
    const commentLen = buf.readUInt16LE(ptr + 32);
    const name = buf.subarray(ptr + 46, ptr + 46 + nameLen).toString('utf8');
    entries.push(name);
    ptr += 46 + nameLen + extraLen + commentLen;
  }
  const sha256 = crypto.createHash('sha256').update(buf).digest('hex');
  return { bytes: buf.length, sha256, entries };
}

function validatePlayStoreBundleAndAssets(opts) {
  if (!ALLOWED_TRACKS.has(opts.track)) {
    throw new Error(`Unsupported --track "${opts.track}". Allowed: ${[...ALLOWED_TRACKS].join(', ')}`);
  }
  if (!ALLOWED_STATUSES.has(opts.status)) {
    throw new Error(`Unsupported --status "${opts.status}". Allowed: ${[...ALLOWED_STATUSES].join(', ')}`);
  }

  const metaPath = path.join(opts.listingDir, 'metadata.json');
  if (!fs.existsSync(metaPath)) {
    throw new Error(`Missing store listing metadata: ${metaPath}`);
  }
  const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
  const checks = [];

  if (meta.packageName !== 'com.robertscreations.ellaworld') {
    throw new Error(`Unexpected packageName "${meta.packageName}" in metadata.json`);
  }
  if (!meta.title || meta.title.length > 30) {
    throw new Error(`Play Store title must be 1..30 chars (got ${meta.title?.length || 0})`);
  }
  if (!meta.shortDescription || meta.shortDescription.length > 80) {
    throw new Error(`Play Store shortDescription must be 1..80 chars (got ${meta.shortDescription?.length || 0})`);
  }
  if (!meta.fullDescription || meta.fullDescription.length > 4000) {
    throw new Error(`Play Store fullDescription must be 1..4000 chars (got ${meta.fullDescription?.length || 0})`);
  }
  for (const [loc, note] of Object.entries(meta.releaseNotes || {})) {
    if (String(note).length > 500) {
      throw new Error(`Release note for ${loc} exceeds 500 chars (${String(note).length})`);
    }
  }
  checks.push({
    check: 'listing_text_limits',
    titleChars: meta.title.length,
    shortDescriptionChars: meta.shortDescription.length,
    fullDescriptionChars: meta.fullDescription.length
  });

  // Validate Icon (512x512, <= 1 MB)
  const iconPath = path.join(opts.listingDir, meta.assets.icon);
  const iconInfo = readPngDimensions(iconPath);
  if (iconInfo.width !== 512 || iconInfo.height !== 512 || iconInfo.bytes > 1048576) {
    throw new Error(`Invalid icon-512x512.png: ${iconInfo.width}x${iconInfo.height} (${iconInfo.bytes} B)`);
  }
  checks.push({ check: 'icon', file: meta.assets.icon, ...iconInfo });

  // Validate Feature Graphic (1024x500, <= 1 MB)
  const fgPath = path.join(opts.listingDir, meta.assets.featureGraphic);
  const fgInfo = readPngDimensions(fgPath);
  if (fgInfo.width !== 1024 || fgInfo.height !== 500 || fgInfo.bytes > 1048576) {
    throw new Error(`Invalid featureGraphic: ${fgInfo.width}x${fgInfo.height} (${fgInfo.bytes} B)`);
  }
  checks.push({ check: 'featureGraphic', file: meta.assets.featureGraphic, ...fgInfo });

  // Validate Screenshot sets
  const screenshotGroups = [
    ['phoneScreenshots', meta.assets.phoneScreenshots || [], 2, 8],
    ['sevenInchScreenshots', meta.assets.sevenInchScreenshots || [], 1, 8],
    ['tenInchScreenshots', meta.assets.tenInchScreenshots || [], 1, 8]
  ];
  for (const [groupName, files, minCount, maxCount] of screenshotGroups) {
    if (files.length < minCount || files.length > maxCount) {
      throw new Error(`${groupName} requires ${minCount}..${maxCount} images (got ${files.length})`);
    }
    for (const rel of files) {
      const fp = path.join(opts.listingDir, rel);
      const info = readPngDimensions(fp);
      if (info.width < 320 || info.height < 320 || info.width > 3840 || info.height > 3840) {
        throw new Error(`${rel} dimensions ${info.width}x${info.height} outside 320..3840px Play Store bounds`);
      }
      if (info.bytes > 8 * 1024 * 1024) {
        throw new Error(`${rel} exceeds 8 MB Play Store screenshot limit`);
      }
      checks.push({ check: groupName, file: rel, ...info });
    }
  }

  // Validate Signed Play Store .aab Bundle
  if (!fs.existsSync(opts.aabPath)) {
    throw new Error(`Signed Play Store AAB not found at ${opts.aabPath}. Run ./scripts/remote_build_android.sh first.`);
  }
  const aabInfo = inspectZipCentralDirectoryEntries(opts.aabPath);
  const entrySet = new Set(aabInfo.entries);
  if (!entrySet.has('BundleConfig.pb')) {
    throw new Error(`${opts.aabPath} missing BundleConfig.pb`);
  }
  if (!entrySet.has('base/manifest/AndroidManifest.xml')) {
    throw new Error(`${opts.aabPath} missing base/manifest/AndroidManifest.xml`);
  }
  const hasArm64Ext = aabInfo.entries.some(
    (e) => e.includes('arm64-v8a/libella_native_net') && e.endsWith('.so')
  );
  if (!hasArm64Ext) {
    throw new Error(`${opts.aabPath} missing arm64-v8a/libella_native_net*.so GDExtension native library`);
  }
  const hasJarSig = aabInfo.entries.some(
    (e) => e.startsWith('META-INF/') && (e.endsWith('.RSA') || e.endsWith('.EC') || e.endsWith('.DSA'))
  );
  if (!hasJarSig) {
    throw new Error(`${opts.aabPath} is not signed with a release keystore (missing META-INF/*.RSA)`);
  }
  checks.push({
    check: 'aab_bundle',
    path: opts.aabPath,
    bytes: aabInfo.bytes,
    sha256: aabInfo.sha256,
    entryCount: aabInfo.entries.length,
    signedReleaseKeystore: true,
    hasArm64NativeExtension: true
  });

  return { meta, checks, aabInfo };
}

function base64UrlEncode(input) {
  const buf = Buffer.isBuffer(input) ? input : Buffer.from(String(input), 'utf8');
  return buf.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

async function mintGoogleAccessToken(serviceAccountJsonPath) {
  const sa = JSON.parse(fs.readFileSync(serviceAccountJsonPath, 'utf8'));
  if (!sa.client_email || !sa.private_key) {
    throw new Error(`Service account JSON ${serviceAccountJsonPath} missing client_email or private_key.`);
  }
  const tokenUri = sa.token_uri || 'https://oauth2.googleapis.com/token';
  const nowSec = Math.floor(Date.now() / 1000);
  const header = { alg: 'RS256', typ: 'JWT' };
  const payload = {
    iss: sa.client_email,
    scope: 'https://www.googleapis.com/auth/androidpublisher',
    aud: tokenUri,
    iat: nowSec,
    exp: nowSec + 3600
  };
  const signingInput = `${base64UrlEncode(JSON.stringify(header))}.${base64UrlEncode(JSON.stringify(payload))}`;
  const signer = crypto.createSign('RSA-SHA256');
  signer.update(signingInput);
  signer.end();
  const signature = signer.sign(sa.private_key);
  const assertion = `${signingInput}.${base64UrlEncode(signature)}`;

  const formBody = new URLSearchParams({
    grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer',
    assertion
  });
  const res = await fetch(tokenUri, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: formBody.toString()
  });
  if (!res.ok) {
    throw new Error(`OAuth2 token exchange failed: HTTP ${res.status} ${await res.text()}`);
  }
  const tokDoc = await res.json();
  return tokDoc.access_token;
}

async function apiJson(accessToken, method, url, body = undefined) {
  const headers = {
    Authorization: `Bearer ${accessToken}`,
    Accept: 'application/json'
  };
  let payload;
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  const res = await fetch(url, { method, headers, body: payload });
  const text = await res.text();
  if (!res.ok) {
    throw new Error(`Play API ${method} ${url} -> HTTP ${res.status}: ${text}`);
  }
  return text ? JSON.parse(text) : {};
}

async function uploadMedia(accessToken, url, contentType, filePath) {
  const bytes = fs.readFileSync(filePath);
  const res = await fetch(url, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${accessToken}`,
      'Content-Type': contentType,
      'Content-Length': String(bytes.length)
    },
    body: bytes
  });
  const text = await res.text();
  if (!res.ok) {
    throw new Error(`Play Upload POST ${url} -> HTTP ${res.status}: ${text}`);
  }
  return text ? JSON.parse(text) : {};
}

async function main() {
  const opts = parseArgs(process.argv);
  const { meta, checks, aabInfo } = validatePlayStoreBundleAndAssets(opts);

  if (opts.dryRun) {
    console.log(
      JSON.stringify(
        {
          ok: true,
          mode: 'dry-run',
          packageName: meta.packageName,
          title: meta.title,
          track: opts.track,
          privacyPolicyUrl: meta.privacyPolicyUrl,
          accountDeletionUrl: meta.accountDeletionUrl,
          aabBytes: aabInfo.bytes,
          aabSha256: aabInfo.sha256,
          validatedChecks: checks.length,
          checks
        },
        null,
        2
      )
    );
    return;
  }

  if (!opts.keyPath || !fs.existsSync(opts.keyPath)) {
    throw new Error(
      'Missing Service Account JSON key. Pass `--key /path/to/service-account.json` (or `--dry-run` to validate locally).'
    );
  }

  const pkg = encodeURIComponent(meta.packageName);
  const lang = encodeURIComponent(meta.defaultLanguage || 'en-US');
  console.log(`🔑 Minting Google Play Android Publisher OAuth2 token...`);
  const accessToken = await mintGoogleAccessToken(opts.keyPath);

  console.log(`📝 Creating Play Store transactional edit for ${meta.packageName}...`);
  const edit = await apiJson(accessToken, 'POST', `${API_ROOT}/${pkg}/edits`, {});
  const editId = encodeURIComponent(edit.id);

  console.log(`📇 Updating App Details (contactEmail=${meta.contactEmail})...`);
  await apiJson(accessToken, 'PUT', `${API_ROOT}/${pkg}/edits/${editId}/details`, {
    defaultLanguage: meta.defaultLanguage || 'en-US',
    contactEmail: meta.contactEmail,
    contactWebsite: meta.contactWebsite
  });

  console.log(`🌐 Updating Store Listing (${meta.defaultLanguage})...`);
  await apiJson(accessToken, 'PUT', `${API_ROOT}/${pkg}/edits/${editId}/listings/${lang}`, {
    language: meta.defaultLanguage || 'en-US',
    title: meta.title,
    shortDescription: meta.shortDescription,
    fullDescription: meta.fullDescription
  });

  const imageBatches = [
    ['icon', [meta.assets.icon]],
    ['featureGraphic', [meta.assets.featureGraphic]],
    ['phoneScreenshots', meta.assets.phoneScreenshots || []],
    ['sevenInchScreenshots', meta.assets.sevenInchScreenshots || []],
    ['tenInchScreenshots', meta.assets.tenInchScreenshots || []]
  ];
  for (const [imageType, files] of imageBatches) {
    if (!files.length) continue;
    await apiJson(
      accessToken,
      'DELETE',
      `${API_ROOT}/${pkg}/edits/${editId}/listings/${lang}/images/${imageType}`
    );
    for (const rel of files) {
      const fullPath = path.join(opts.listingDir, rel);
      console.log(`🖼️  Uploading ${imageType}: ${rel}...`);
      await uploadMedia(
        accessToken,
        `${UPLOAD_ROOT}/${pkg}/edits/${editId}/listings/${lang}/images/${imageType}?uploadType=media`,
        'image/png',
        fullPath
      );
    }
  }

  console.log(`📦 Uploading signed Android App Bundle (${path.basename(opts.aabPath)}, ${aabInfo.bytes} bytes)...`);
  const bundleRes = await uploadMedia(
    accessToken,
    `${UPLOAD_ROOT}/${pkg}/edits/${editId}/bundles?uploadType=media`,
    'application/octet-stream',
    opts.aabPath
  );
  const versionCode = bundleRes.versionCode;

  const releaseNotes = Object.entries(meta.releaseNotes || {}).map(([language, text]) => ({
    language,
    text: String(text)
  }));

  console.log(`🚀 Assigning versionCode ${versionCode} to track "${opts.track}" (status=${opts.status})...`);
  await apiJson(
    accessToken,
    'PUT',
    `${API_ROOT}/${pkg}/edits/${editId}/tracks/${encodeURIComponent(opts.track)}`,
    {
      track: opts.track,
      releases: [
        {
          name: `v1.0.1 (${versionCode})`,
          versionCodes: [String(versionCode)],
          status: opts.status,
          releaseNotes
        }
      ]
    }
  );

  const commitQuery = opts.changesNotSentForReview ? '?changesNotSentForReview=true' : '';
  console.log(`✅ Committing Play Store edit ${edit.id}...`);
  const committed = await apiJson(
    accessToken,
    'POST',
    `${API_ROOT}/${pkg}/edits/${editId}:commit${commitQuery}`
  );

  console.log(
    JSON.stringify(
      {
        ok: true,
        mode: 'published',
        packageName: meta.packageName,
        editId: committed.id || edit.id,
        versionCode,
        track: opts.track,
        status: opts.status
      },
      null,
      2
    )
  );
}

main().catch((err) => {
  console.error(`ERROR: ${err.message}`);
  process.exit(1);
});
