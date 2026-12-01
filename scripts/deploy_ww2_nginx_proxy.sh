#!/usr/bin/env bash
# Non-destructively deploys `deploy/nginx-ella-world.conf` and the LAN `:4444` + `:443`
# `robertscreations.com` Nginx vhost listener onto `ww2` (`192.168.11.32`) so LAN split-DNS
# workstations resolving `robertscreations.com -> 192.168.11.32` can reach both
# `https://robertscreations.com/ella-world` (:443) and `https://robertscreations.com:4444/ella-world` (:4444).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

WW2_HOST="${ELLA_WW2_SSH_HOST:-ww2}"
SNIPPET_SRC="${REPO_ROOT}/deploy/nginx-ella-world.conf"
VHOST_SRC="${REPO_ROOT}/deploy/nginx-robertscreations-vhost.conf"

if [[ ! -f "${SNIPPET_SRC}" ]]; then
  echo "ERROR: ${SNIPPET_SRC} not found." >&2
  exit 1
fi
if [[ ! -f "${VHOST_SRC}" ]]; then
  echo "ERROR: ${VHOST_SRC} not found." >&2
  exit 1
fi

STAMP="$(date +%Y%m%d-%H%M%S)"

echo "🚀 [1/3] Uploading Nginx snippet & vhost config to ${WW2_HOST}:~/deploy-stage/ella-world-nginx/..."
ssh -o BatchMode=yes "${WW2_HOST}" "mkdir -p ~/deploy-stage/ella-world-nginx"
scp -q "${SNIPPET_SRC}" "${WW2_HOST}:~/deploy-stage/ella-world-nginx/ella_world_standalone.conf"
scp -q "${VHOST_SRC}" "${WW2_HOST}:~/deploy-stage/ella-world-nginx/robertscreations.com"

echo "🛡️  [2/3] Backing up existing Nginx configs non-destructively & validating syntax..."
ssh -o BatchMode=yes "${WW2_HOST}" "sudo -n mkdir -p /var/backups/nginx-ella-world && \
  sudo -n cp -p /etc/nginx/snippets/ella_world_standalone.conf /var/backups/nginx-ella-world/ella_world_standalone.conf.bak.${STAMP} && \
  sudo -n cp -p /etc/nginx/sites-available/robertscreations.com /var/backups/nginx-ella-world/robertscreations.com.bak.${STAMP} && \
  sudo -n cp ~/deploy-stage/ella-world-nginx/ella_world_standalone.conf /etc/nginx/snippets/ella_world_standalone.conf && \
  sudo -n cp ~/deploy-stage/ella-world-nginx/robertscreations.com /etc/nginx/sites-available/robertscreations.com && \
  sudo -n nginx -t"

echo "🔄 [3/3] Reloading Nginx on ${WW2_HOST}..."
ssh -o BatchMode=yes "${WW2_HOST}" "sudo -n systemctl reload nginx && sleep 2 && ss -tuln | grep -E ':443|:4444'"

echo "✅ Nginx dual-port (:443 + :4444) reverse proxy active on ${WW2_HOST}!"
