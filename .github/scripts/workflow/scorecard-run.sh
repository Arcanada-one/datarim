#!/usr/bin/env bash
set -euo pipefail

# Run OpenSSF Scorecard using the pinned static Linux/amd64 CLI binary (zero Docker).
SCORECARD_VERSION="v5.7.0"
SCORECARD_TARBALL="scorecard_5.7.0_linux_amd64.tar.gz"
SCORECARD_SHA256="3b08ec0a8681806c3e744ec9210742a502c7d66f06f25523b70f7128738235d3"
SCORECARD_URL="https://github.com/ossf/scorecard/releases/download/${SCORECARD_VERSION}/${SCORECARD_TARBALL}"

tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT

curl -fsSL --proto '=https' --tlsv1.2 "$SCORECARD_URL" -o "${tmpdir}/${SCORECARD_TARBALL}"
printf '%s  %s\n' "$SCORECARD_SHA256" "${tmpdir}/${SCORECARD_TARBALL}" | sha256sum --check --strict
tar -xzf "${tmpdir}/${SCORECARD_TARBALL}" -C "$tmpdir" scorecard
chmod 0755 "${tmpdir}/scorecard"

"${tmpdir}/scorecard" \
  --repo="github.com/${GITHUB_REPOSITORY}" \
  --commit="${GITHUB_SHA}" \
  --format=json \
  --show-details \
  -o results.json
