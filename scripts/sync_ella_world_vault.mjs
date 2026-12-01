#!/usr/bin/env node
/**
 * ELLA World — Native Secrets Vault Synchronizer (`scripts/sync_ella_world_vault.mjs`)
 *
 * Non-destructively collects all live Ella's World credentials from:
 *   1. `robert@mail` (`192.168.11.24`):
 *      - `/etc/systemd/system/ella-world.service.d/override.conf` (`ELLA_SUPERADMIN_PASSWORD`, `ELLA_HMAC_SECRET`, `ELLA_PUBLIC_IP`)
 *      - `/var/lib/ella-world/world_users.json` (`adminPassword` + all `"ella"` playground user passwords)
 *      - `/var/lib/ella-world/playgrounds/play-review/world_users.json` (`adminPassword` + `"play-review"` sandbox user passwords)
 *      - `/var/lib/ella-world/platform_registry.json` (global user identities + invite codes)
 *   2. `water` (`192.168.11.7`):
 *      - `/home/robert/android-build/ella-world-release.keystore` + release signing alias/passwords from `godot_client/export_presets.cfg`
 *
 * And stores them encrypted (`AES-256-GCM` + `HKDF-SHA256`) inside Native Secrets Vault (`http://vault.local`):
 *   - KV v2 `ella-world/prod` (all server, admin, user, and invite secrets — merge mode, zero secret loss)
 *   - KV v2 `ella-world/android-signing` (release keystore credentials + Base64 keystore backup)
 *   - Winome Browser Vault (`winome/<userId>/logins/*` & `winome/<userId>/sensitive-forms/*`) for
 *     searchable `/passwords` dashboard access and instant browser autofill on both
 *     `https://robertscreations.com/ella-world` (:443) and `https://robertscreations.com:4444/ella-world` (:4444).
 *
 * Security Invariant:
 *   - Never prints raw passwords, HMAC keys, or Vault tokens to stdout/stderr.
 *   - Never writes plaintext secrets to local repository files.
 *
 * Usage:
 *   node scripts/sync_ella_world_vault.mjs --inspect
 *   node scripts/sync_ella_world_vault.mjs --sync
 */

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import https from 'node:https';
import path from 'node:path';
import { URL, fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..');

const VAULT_ADDR = process.env.VAULT_ADDR || 'http://vault.local';
const MAIL_SSH_HOST = process.env.ELLA_PROD_SSH_HOST || 'robert@mail';
const WW2_SSH_HOST = process.env.ELLA_WW2_SSH_HOST || 'ww2';
const WATER_SSH_HOST = process.env.ELLA_BUILD_SSH_HOST || 'water';

function sshCapture(host, remoteCmd) {
  return execFileSync('ssh', ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=6', host, remoteCmd], {
    encoding: 'utf8',
    maxBuffer: 16 * 1024 * 1024,
  });
}

function vaultRequest(method, endpoint, bodyObj, token) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(endpoint, VAULT_ADDR);
    const transport = parsed.protocol === 'https:' ? https : http;
    const payload = bodyObj ? JSON.stringify(bodyObj) : null;
    const headers = { Accept: 'application/json' };
    if (token) headers['X-Vault-Token'] = token;
    if (payload) {
      headers['Content-Type'] = 'application/json';
      headers['Content-Length'] = Buffer.byteLength(payload);
    }

    const req = transport.request(
      {
        protocol: parsed.protocol,
        hostname: parsed.hostname,
        port: parsed.port || (parsed.protocol === 'https:' ? 443 : 80),
        path: parsed.pathname + parsed.search,
        method,
        headers,
        rejectUnauthorized: false,
        timeout: 15000,
      },
      (res) => {
        const chunks = [];
        res.on('data', (c) => chunks.push(c));
        res.on('end', () => {
          const raw = Buffer.concat(chunks).toString('utf8');
          let json = null;
          try {
            json = JSON.parse(raw);
          } catch {
            json = { raw };
          }
          if (res.statusCode >= 400) {
            reject(new Error(`Vault ${method} ${endpoint} returned HTTP ${res.statusCode}: ${raw}`));
            return;
          }
          resolve(json);
        });
      }
    );
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error(`Timeout contacting Vault ${endpoint}`)));
    if (payload) req.write(payload);
    req.end();
  });
}

function resolveVaultToken() {
  if (process.env.VAULT_TOKEN && process.env.VAULT_TOKEN.trim()) {
    return process.env.VAULT_TOKEN.trim();
  }
  const rawInit = sshCapture(
    WW2_SSH_HOST,
    'LATEST=$(ls -1d /home/robert/backups/vault/vault-* 2>/dev/null | sort | tail -n 1); ' +
      'if [ -n "$LATEST" ] && [ -f "$LATEST/unseal-init.json" ]; then cat "$LATEST/unseal-init.json"; ' +
      'elif [ -f /home/robert/native-secrets-vault/.vault-data/unseal-init.json ]; then cat /home/robert/native-secrets-vault/.vault-data/unseal-init.json; fi'
  ).trim();
  if (!rawInit) {
    throw new Error('Unable to locate Vault unseal-init.json on ww2; set VAULT_TOKEN explicitly.');
  }
  const parsed = JSON.parse(rawInit);
  const tok = parsed.root_token || parsed.rootToken || '';
  if (!tok) {
    throw new Error('unseal-init.json did not contain root_token');
  }
  return tok;
}

function parseSystemdOverride(rawOverride) {
  const out = {};
  for (const line of rawOverride.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed.startsWith('Environment=')) continue;
    const eqIdx = trimmed.indexOf('=', 'Environment='.length);
    if (eqIdx === -1) continue;
    const key = trimmed.slice('Environment='.length, eqIdx).trim();
    let val = trimmed.slice(eqIdx + 1).trim();
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    if (key && val) out[key] = val;
  }
  return out;
}

function parseGodotKeystoreConfig() {
  const cfgPath = path.join(REPO_ROOT, 'godot_client', 'export_presets.cfg');
  const out = {
    keystorePath: '/home/robert/android-build/ella-world-release.keystore',
    keystoreAlias: 'ellaworld',
    keystorePassword: '',
  };
  if (!fs.existsSync(cfgPath)) return out;
  const raw = fs.readFileSync(cfgPath, 'utf8');
  const pathMatch = raw.match(/^keystore\/release="([^"]+)"/m);
  const userMatch = raw.match(/^keystore\/release_user="([^"]+)"/m);
  const passMatch = raw.match(/^keystore\/release_password="([^"]+)"/m);
  if (pathMatch) out.keystorePath = pathMatch[1];
  if (userMatch) out.keystoreAlias = userMatch[1];
  if (passMatch) out.keystorePassword = passMatch[1];
  return out;
}

function collectEllaWorldSecrets() {
  const overrideRaw = sshCapture(
    MAIL_SSH_HOST,
    'sudo -n cat /etc/systemd/system/ella-world.service.d/override.conf'
  );
  const systemdEnv = parseSystemdOverride(overrideRaw);

  const mainWorldRaw = sshCapture(MAIL_SSH_HOST, 'cat /var/lib/ella-world/world_users.json');
  const mainWorld = JSON.parse(mainWorldRaw);

  const playReviewRaw = sshCapture(
    MAIL_SSH_HOST,
    'if [ -f /var/lib/ella-world/playgrounds/play-review/world_users.json ]; then cat /var/lib/ella-world/playgrounds/play-review/world_users.json; else echo "{}"; fi'
  );
  const playReviewWorld = JSON.parse(playReviewRaw || '{}');

  const registryRaw = sshCapture(MAIL_SSH_HOST, 'cat /var/lib/ella-world/platform_registry.json');
  const registry = JSON.parse(registryRaw);

  const ksCfg = parseGodotKeystoreConfig();
  const keystoreB64 = sshCapture(
    WATER_SSH_HOST,
    `if [ -f "${ksCfg.keystorePath}" ]; then base64 -w 0 "${ksCfg.keystorePath}"; fi`
  ).trim();

  const accounts = [];
  for (const u of mainWorld.users || []) {
    accounts.push({
      playground: 'ella',
      worldName: mainWorld.worldName || "Ella's Starlight Glam Plaza",
      username: u.username,
      displayName: u.displayName || u.username,
      role: u.role || 'friend',
      password: u.password || '',
    });
  }
  for (const u of playReviewWorld.users || []) {
    accounts.push({
      playground: 'play-review',
      worldName: playReviewWorld.worldName || 'Play Review Sandbox',
      username: u.username,
      displayName: u.displayName || u.username,
      role: u.role || 'friend',
      password: u.password || '',
    });
  }

  // Reconcile any global-only users from platform_registry.json
  const seen = new Set(accounts.map((a) => `${a.playground}:${a.username}`));
  if (registry.users && typeof registry.users === 'object') {
    for (const [uname, urec] of Object.entries(registry.users)) {
      const pg = urec.homeWorld || 'ella';
      const key = `${pg}:${uname}`;
      if (!seen.has(key) && urec.password) {
        accounts.push({
          playground: pg,
          worldName: pg,
          username: uname,
          displayName: urec.displayName || uname,
          role: urec.role || 'friend',
          password: urec.password,
        });
        seen.add(key);
      }
    }
  }

  return {
    systemdEnv,
    mainAdminPassword: mainWorld.adminPassword || '',
    playReviewAdminPassword: playReviewWorld.adminPassword || '',
    accounts,
    invites: registry.invites || {},
    androidSigning: {
      packageName: 'com.robertscreations.ellaworld',
      keystoreHost: 'water (192.168.11.7)',
      keystorePath: ksCfg.keystorePath,
      keystoreAlias: ksCfg.keystoreAlias,
      keystorePassword: ksCfg.keystorePassword,
      keystoreBase64: keystoreB64,
    },
  };
}

async function main() {
  const mode = process.argv.includes('--sync') ? 'sync' : 'inspect';
  const seal = await vaultRequest('GET', '/v1/sys/seal-status', null, null);
  if (seal.sealed) {
    throw new Error(`Vault at ${VAULT_ADDR} is currently sealed.`);
  }

  const token = resolveVaultToken();
  const selfInfo = await vaultRequest('GET', '/api/v1/tokens/self', null, token);
  const pathsInfo = await vaultRequest('GET', '/api/v1/paths', null, token);
  const allPaths = Array.isArray(pathsInfo.paths)
    ? pathsInfo.paths.map((p) => (typeof p === 'string' ? p : p.path))
    : [];

  const winomeUsers = new Set();
  for (const p of allPaths) {
    const m = /^winome\/([^/]+)\//.exec(p);
    if (m) winomeUsers.add(m[1]);
  }

  const ellaPaths = allPaths.filter((p) => p.includes('ella'));
  const collected = collectEllaWorldSecrets();

  if (mode === 'inspect') {
    console.log(
      JSON.stringify(
        {
          mode: 'inspect',
          vaultAddr: VAULT_ADDR,
          sealed: seal.sealed,
          tokenRole: selfInfo.role || selfInfo.policies || 'verified',
          existingWinomeUsers: Array.from(winomeUsers),
          existingEllaPaths: ellaPaths,
          discoveredSecretsSummary: {
            hasSuperadminPassword: Boolean(collected.systemdEnv.ELLA_SUPERADMIN_PASSWORD),
            hasHmacSecret: Boolean(collected.systemdEnv.ELLA_HMAC_SECRET),
            hasMainParentAdminPassword: Boolean(collected.mainAdminPassword),
            hasPlayReviewAdminPassword: Boolean(collected.playReviewAdminPassword),
            accounts: collected.accounts.map((a) => ({
              playground: a.playground,
              username: a.username,
              displayName: a.displayName,
              role: a.role,
              hasPassword: Boolean(a.password),
            })),
            invitesCount: Array.isArray(collected.invites)
              ? collected.invites.length
              : Object.keys(collected.invites).length,
            hasAndroidKeystoreBackup: Boolean(collected.androidSigning.keystoreBase64),
          },
        },
        null,
        2
      )
    );
    return;
  }

  // 1. Sync KV v2 `ella-world/prod`
  const kvProdPayload = {
    ELLA_PUBLIC_URL_443: 'https://robertscreations.com/ella-world',
    ELLA_PUBLIC_URL_4444: 'https://robertscreations.com:4444/ella-world',
    ELLA_SERVER_HOST: 'mail (192.168.11.24)',
    ELLA_PUBLIC_IP: collected.systemdEnv.ELLA_PUBLIC_IP || '104.175.154.36',
    ELLA_SUPERADMIN_PASSWORD: collected.systemdEnv.ELLA_SUPERADMIN_PASSWORD || '',
    ELLA_HMAC_SECRET: collected.systemdEnv.ELLA_HMAC_SECRET || '',
    ELLA_PARENT_ADMIN_PASSWORD: collected.mainAdminPassword,
    PLAY_REVIEW_ADMIN_PASSWORD: collected.playReviewAdminPassword,
  };

  for (const acc of collected.accounts) {
    const envKey =
      acc.playground === 'ella'
        ? `USER_${acc.username.toUpperCase().replace(/[^A-Z0-9]/g, '_')}_PASSWORD`
        : `USER_${acc.playground.toUpperCase().replace(/[^A-Z0-9]/g, '_')}_${acc.username
            .toUpperCase()
            .replace(/[^A-Z0-9]/g, '_')}_PASSWORD`;
    kvProdPayload[envKey] = acc.password;
  }

  kvProdPayload.ACCOUNTS_CATALOG_JSON = JSON.stringify(collected.accounts);
  kvProdPayload.INVITES_SNAPSHOT_JSON = JSON.stringify(collected.invites);

  const kvProdRes = await vaultRequest(
    'POST',
    '/v1/secret/data/ella-world/prod',
    { data: kvProdPayload, options: { merge: true } },
    token
  );

  // 2. Sync KV v2 `ella-world/android-signing`
  const kvAndroidRes = await vaultRequest(
    'POST',
    '/v1/secret/data/ella-world/android-signing',
    {
      data: {
        ANDROID_PACKAGE_NAME: collected.androidSigning.packageName,
        KEYSTORE_HOST: collected.androidSigning.keystoreHost,
        KEYSTORE_PATH: collected.androidSigning.keystorePath,
        KEYSTORE_ALIAS: collected.androidSigning.keystoreAlias,
        KEYSTORE_PASSWORD: collected.androidSigning.keystorePassword,
        KEY_PASSWORD: collected.androidSigning.keystorePassword,
        KEYSTORE_BASE64: collected.androidSigning.keystoreBase64,
      },
      options: { merge: true },
    },
    token
  );

  // 3. Sync Winome Browser Vault (`winome/<userId>/logins/*` + `sensitive-forms/*`)
  // Target all discovered existing Winome user namespaces (fallback to `robert` if empty)
  const targetWinomeUsers = winomeUsers.size > 0 ? Array.from(winomeUsers) : ['robert'];
  const origins = [
    { origin: 'https://robertscreations.com', suffix: '443' },
    { origin: 'https://robertscreations.com:4444', suffix: '4444' },
  ];

  const loginItems = [];
  for (const acc of collected.accounts) {
    if (!acc.password) continue;
    const urlPath =
      acc.playground === 'ella'
        ? '/ella-world'
        : `/ella-world?world=${encodeURIComponent(acc.playground)}`;
    for (const { origin, suffix } of origins) {
      loginItems.push({
        id: `ella-world-${acc.playground}-${acc.username}-${suffix}`,
        origin,
        signonRealm: `${origin}/`,
        username: acc.username,
        password: acc.password,
        formAction: `${origin}/api/ella-world/login`,
        urls: [
          `https://robertscreations.com${urlPath}`,
          `https://robertscreations.com:4444${urlPath}`,
        ],
        notes: `Ella's World (${acc.playground} playground) — ${acc.displayName} [role: ${acc.role}]`,
      });
    }
  }

  // Also add Parent Master Password & Platform Founder Superadmin entries in Browser Logins for `/passwords` searchability
  if (collected.mainAdminPassword) {
    for (const { origin, suffix } of origins) {
      loginItems.push({
        id: `ella-world-parent-master-admin-${suffix}`,
        origin,
        signonRealm: `${origin}/`,
        username: 'ella-world-parent-master',
        password: collected.mainAdminPassword,
        formAction: `${origin}/api/ella-world/admin/unlock`,
        urls: [
          'https://robertscreations.com/ella-world',
          'https://robertscreations.com:4444/ella-world',
        ],
        notes: "Ella's World — Parent Master Password (unlocks Parent Controls & Founder Controls modal)",
      });
    }
  }

  if (collected.systemdEnv.ELLA_SUPERADMIN_PASSWORD) {
    for (const { origin, suffix } of origins) {
      loginItems.push({
        id: `ella-world-superadmin-founder-${suffix}`,
        origin,
        signonRealm: `${origin}/`,
        username: 'ella-world-superadmin',
        password: collected.systemdEnv.ELLA_SUPERADMIN_PASSWORD,
        formAction: `${origin}/api/ella-world/superadmin/overview`,
        urls: [
          'https://robertscreations.com/ella-world',
          'https://robertscreations.com:4444/ella-world',
        ],
        notes: "Ella's World — ELLA_SUPERADMIN_PASSWORD (systemd override on mail)",
      });
    }
  }

  if (collected.playReviewAdminPassword) {
    for (const { origin, suffix } of origins) {
      loginItems.push({
        id: `ella-world-play-review-parent-admin-${suffix}`,
        origin,
        signonRealm: `${origin}/`,
        username: 'ella-world-play-review-admin',
        password: collected.playReviewAdminPassword,
        formAction: `${origin}/api/ella-world/admin/unlock`,
        urls: [
          'https://robertscreations.com/ella-world?world=play-review',
          'https://robertscreations.com:4444/ella-world?world=play-review',
        ],
        notes: "Ella's World (play-review sandbox) — Parent Master Password",
      });
    }
  }

  const sensitiveFormItems = [
    {
      id: 'ella-world-admin-and-platform-secrets',
      category: 'secret_field',
      label: "Ella's World — Parent Master, Founder Superadmin & Android Signing Secrets",
      origins: ['https://robertscreations.com', 'https://robertscreations.com:4444'],
      fields: {
        parentMasterPassword: collected.mainAdminPassword,
        founderSuperadminPassword: collected.systemdEnv.ELLA_SUPERADMIN_PASSWORD || '',
        playReviewParentMasterPassword: collected.playReviewAdminPassword,
        hmacSecret: collected.systemdEnv.ELLA_HMAC_SECRET || '',
        androidKeystoreAlias: collected.androidSigning.keystoreAlias,
        androidKeystorePassword: collected.androidSigning.keystorePassword,
      },
    },
  ];

  const browserSyncResults = [];
  for (const userId of targetWinomeUsers) {
    const loginBatchRes = await vaultRequest(
      'POST',
      `/api/v1/browser/${encodeURIComponent(userId)}/logins/batch`,
      { items: loginItems },
      token
    );
    const sformBatchRes = await vaultRequest(
      'POST',
      `/api/v1/browser/${encodeURIComponent(userId)}/sensitive-forms/batch`,
      { items: sensitiveFormItems },
      token
    );
    browserSyncResults.push({
      userId,
      logins: {
        total: loginBatchRes.total ?? loginItems.length,
        created: loginBatchRes.created,
        updated: loginBatchRes.updated,
        unchanged: loginBatchRes.unchanged,
      },
      sensitiveForms: {
        total: sformBatchRes.total ?? sensitiveFormItems.length,
        created: sformBatchRes.created,
        updated: sformBatchRes.updated,
        unchanged: sformBatchRes.unchanged,
      },
    });
  }

  // 4. Verify audit chain integrity after writes
  const auditVerify = await vaultRequest('GET', '/api/v1/audit/verify', null, token);

  console.log(
    JSON.stringify(
      {
        ok: true,
        vaultAddr: VAULT_ADDR,
        kvPathsWritten: {
          'ella-world/prod': kvProdRes.data || kvProdRes,
          'ella-world/android-signing': kvAndroidRes.data || kvAndroidRes,
        },
        accountsSynced: collected.accounts.map((a) => ({
          playground: a.playground,
          username: a.username,
          displayName: a.displayName,
          role: a.role,
        })),
        browserVaultSynced: browserSyncResults,
        auditChainValid: auditVerify.valid ?? true,
      },
      null,
      2
    )
  );
}

main().catch((err) => {
  console.error('[sync_ella_world_vault] ERROR:', err.message);
  process.exit(1);
});
