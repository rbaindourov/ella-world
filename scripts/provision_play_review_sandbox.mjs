#!/usr/bin/env node
/**
 * Idempotently provisions & verifies the isolated Google Play Reviewer Sandbox Playground
 * (`play-review`) on `ella-world-server` (`scripts/provision_play_review_sandbox.mjs`).
 *
 * Ensures:
 *   1. Playground `play-review` ("Play Store Review Sandbox") exists completely isolated from
 *      Ella's private `"ella"` playground, with `reviewhost` (`role: "host"`).
 *   2. Reviewer friend account `playreviewer` (`PlayReview-Star2026!`, `role: "friend"`, `500` coins)
 *      is provisioned, mapped in `platform_registry.json` (`home_world: "play-review"`), and verified
 *      to log in cleanly even when `worldSlug` is omitted on the Sign-In screen.
 *   3. At least one active multi-use (`maxUses: 50`, non-expiring) `STAR-XXXX-XXXX` Friend Invite
 *      exists in `play-review` so Google Play reviewers can also test invite-only signup.
 */

import { execFileSync } from 'node:child_process';

process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';

const BASE_URL = process.env.ELLA_BASE_URL || 'https://192.168.11.24:4444';
const SSH_HOST = process.env.ELLA_PROD_SSH_HOST || 'robert@mail';
const SANDBOX_SLUG = 'play-review';
const SANDBOX_NAME = 'Play Store Review Sandbox';
const HOST_USER = 'reviewhost';
const HOST_PW = 'ReviewHost-2026!';
const REVIEWER_USER = 'playreviewer';
const REVIEWER_PW = 'PlayReview-Star2026!';

function resolveSuperadminPassword(sshHost) {
  const rawOverride = execFileSync(
    'ssh',
    [
      '-o',
      'BatchMode=yes',
      sshHost,
      'sudo -n grep -h "^Environment=ELLA_SUPERADMIN_PASSWORD=" /etc/systemd/system/ella-world.service.d/*.conf /etc/systemd/system/ella-world.service 2>/dev/null | tail -n 1 || true'
    ],
    { encoding: 'utf8' }
  ).trim();
  if (rawOverride) {
    return rawOverride.replace(/^Environment=ELLA_SUPERADMIN_PASSWORD=/, '').replace(/^"|"$/g, '');
  }
  const rawJson = execFileSync(
    'ssh',
    ['-o', 'BatchMode=yes', sshHost, 'cat /var/lib/ella-world/world_users.json'],
    { encoding: 'utf8' }
  );
  return JSON.parse(rawJson).adminPassword;
}

function readExistingSandboxAdminPassword(sshHost) {
  const raw = execFileSync(
    'ssh',
    [
      '-o',
      'BatchMode=yes',
      sshHost,
      `cat /var/lib/ella-world/playgrounds/${SANDBOX_SLUG}/world_users.json 2>/dev/null || true`
    ],
    { encoding: 'utf8' }
  ).trim();
  if (!raw) return '';
  return JSON.parse(raw).adminPassword || '';
}

async function apiJson(path, method = 'GET', body = undefined, bearer = '') {
  const headers = { Accept: 'application/json' };
  let payload;
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  if (bearer) {
    headers.Authorization = `Bearer ${bearer}`;
  }
  const res = await fetch(`${BASE_URL}${path}`, { method, headers, body: payload });
  const text = await res.text();
  const data = text ? JSON.parse(text) : {};
  return { status: res.status, ok: res.ok, data };
}

async function main() {
  const superPw = resolveSuperadminPassword(SSH_HOST);
  const superLogin = await apiJson('/api/ella-world/superadmin/login', 'POST', {
    password: superPw
  });
  if (!superLogin.ok) {
    throw new Error(`Superadmin login failed (${superLogin.status}): ${JSON.stringify(superLogin.data)}`);
  }
  const superToken = superLogin.data.superadminToken;
  const playgrounds = superLogin.data.platform?.playgrounds || [];
  const exists = playgrounds.some((p) => p.slug === SANDBOX_SLUG);

  let sandboxAdminPw = readExistingSandboxAdminPassword(SSH_HOST) || 'PlayReview-Admin-2026!';

  if (!exists) {
    const famInv = await apiJson(
      '/api/ella-world/superadmin/invites',
      'POST',
      {
        action: 'create',
        labelNote: 'Google Play Reviewer Sandbox Provisioning',
        maxUses: 1,
        expiresInHours: 24
      },
      superToken
    );
    if (!famInv.ok) {
      throw new Error(`Failed to create FAMILY founder code: ${JSON.stringify(famInv.data)}`);
    }
    const famCode = famInv.data.invite.code;
    const created = await apiJson('/api/ella-world/invites/redeem-family', 'POST', {
      code: famCode,
      worldName: SANDBOX_NAME,
      worldSlug: SANDBOX_SLUG,
      adminPassword: sandboxAdminPw,
      hostUsername: HOST_USER,
      hostDisplayName: 'Sandbox Host',
      hostPassword: HOST_PW,
      clientId: 'provision_sandbox_host'
    });
    if (!created.ok) {
      throw new Error(`Failed to create ${SANDBOX_SLUG} playground: ${JSON.stringify(created.data)}`);
    }
    if (created.data.token) {
      await apiJson('/api/ella-world/logout', 'POST', { token: created.data.token });
    }
  }

  // Authenticate as Parent Admin of `play-review`
  const admLogin = await apiJson('/api/ella-world/admin/login', 'POST', {
    password: sandboxAdminPw,
    worldSlug: SANDBOX_SLUG
  });
  if (!admLogin.ok) {
    throw new Error(`Admin login to ${SANDBOX_SLUG} failed: ${JSON.stringify(admLogin.data)}`);
  }
  const adminToken = admLogin.data.adminToken;

  // Ensure active multi-use STAR invite exists in `play-review`
  const invList = await apiJson('/api/ella-world/admin/invites', 'GET', undefined, adminToken);
  const activeInvites = (invList.data.invites || []).filter(
    (inv) => inv.status === 'active' && inv.uses < inv.maxUses
  );
  let activeStarCode = activeInvites[0]?.code || '';
  if (!activeStarCode) {
    const minted = await apiJson(
      '/api/ella-world/admin/invites',
      'POST',
      {
        action: 'create',
        labelNote: 'Google Play Reviewer Invite Code',
        maxUses: 50,
        expiresInHours: 0,
        starterCoins: 500,
        presetChatMode: 'normal',
        presetVoiceMuted: false,
        presetCanBuild: true,
        presetCanTrade: true
      },
      adminToken
    );
    if (!minted.ok) {
      throw new Error(`Failed to mint STAR invite in ${SANDBOX_SLUG}: ${JSON.stringify(minted.data)}`);
    }
    activeStarCode = minted.data.invite.code;
  }

  // Ensure `playreviewer` exists as a `friend` account in `play-review` (via invite redemption if new, or admin upsert if existing)
  const testLogin = await apiJson('/api/ella-world/login', 'POST', {
    username: REVIEWER_USER,
    password: REVIEWER_PW,
    worldSlug: SANDBOX_SLUG,
    clientId: 'provision_probe'
  });
  if (testLogin.ok && testLogin.data.token) {
    await apiJson('/api/ella-world/logout', 'POST', { token: testLogin.data.token });
  } else {
    const redeemed = await apiJson('/api/ella-world/invites/redeem', 'POST', {
      code: activeStarCode,
      username: REVIEWER_USER,
      displayName: 'Play Reviewer',
      password: REVIEWER_PW,
      clientId: 'provision_redeem'
    });
    if (redeemed.ok && redeemed.data.token) {
      await apiJson('/api/ella-world/logout', 'POST', { token: redeemed.data.token });
    } else {
      const upserted = await apiJson(
        '/api/ella-world/admin/users',
        'POST',
        {
          username: REVIEWER_USER,
          displayName: 'Play Reviewer',
          password: REVIEWER_PW,
          role: 'friend'
        },
        adminToken
      );
      if (!upserted.ok) {
        throw new Error(`Failed to provision ${REVIEWER_USER}: ${JSON.stringify(upserted.data)}`);
      }
    }
  }

  // Verify default-blank-slug login routes `playreviewer` cleanly into `play-review` (never `"ella"`)!
  const blankSlugLogin = await apiJson('/api/ella-world/login', 'POST', {
    username: REVIEWER_USER,
    password: REVIEWER_PW,
    clientId: 'verify_reviewer_isolation'
  });
  if (!blankSlugLogin.ok) {
    throw new Error(`Blank-slug reviewer login failed: ${JSON.stringify(blankSlugLogin.data)}`);
  }
  if (blankSlugLogin.data.worldSlug !== SANDBOX_SLUG) {
    throw new Error(
      `Expected reviewer worldSlug="${SANDBOX_SLUG}", got "${blankSlugLogin.data.worldSlug}"`
    );
  }
  await apiJson('/api/ella-world/logout', 'POST', { token: blankSlugLogin.data.token });

  console.log(
    JSON.stringify(
      {
        ok: true,
        sandboxWorldSlug: SANDBOX_SLUG,
        sandboxWorldName: SANDBOX_NAME,
        reviewerUsername: REVIEWER_USER,
        reviewerRole: 'friend',
        activeFriendInviteCode: activeStarCode,
        verifiedIsolatedFromEllaWorld: true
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
