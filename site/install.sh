#!/bin/sh
set -eu

VERSION="${WB_UMEC_VERSION:-0.6.3}"
PACKAGE="wb-umec-mqtt-v3-agent_${VERSION}_all.deb"
BASE_URL="https://github.com/tigramaan/wb-umec-mqtt-v3/releases/download/v${VERSION}"
REQUIRED_HOMEUI_VERSION="2.238.6"

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

if [ "$(id -u)" -ne 0 ]; then
    fail "run as root, for example: curl -fsSL https://tigramaan.github.io/wb-umec-mqtt-v3/install.sh | sudo sh"
fi

case "$VERSION" in
    ''|*[!0-9.]*|.*|*..*|*.) fail "invalid WB_UMEC_VERSION" ;;
esac

for command in curl sha256sum awk grep dpkg-query apt-get mktemp; do
    command -v "$command" >/dev/null 2>&1 || fail "required command is missing: $command"
done

HOMEUI_VERSION="$(dpkg-query -W -f='${Version}' wb-mqtt-homeui 2>/dev/null || true)"
if [ "$HOMEUI_VERSION" != "$REQUIRED_HOMEUI_VERSION" ]; then
    fail "wb-mqtt-homeui ${REQUIRED_HOMEUI_VERSION} is required; installed: ${HOMEUI_VERSION:-not installed}"
fi

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT HUP INT TERM

curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error \
    --retry 3 --retry-delay 1 --output "$WORKDIR/$PACKAGE" "$BASE_URL/$PACKAGE"
curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error \
    --retry 3 --retry-delay 1 --output "$WORKDIR/SHA256SUMS" "$BASE_URL/SHA256SUMS"

EXPECTED="$(awk -v package="$PACKAGE" '$2 == package {print $1}' "$WORKDIR/SHA256SUMS")"
case "$EXPECTED" in
    [0-9a-fA-F][0-9a-fA-F]*) ;;
    *) fail "release checksum for $PACKAGE is missing or invalid" ;;
esac

if [ "${#EXPECTED}" -ne 64 ]; then
    fail "release checksum length is invalid"
fi

ACTUAL="$(sha256sum "$WORKDIR/$PACKAGE" | awk '{print $1}')"
if [ "$ACTUAL" != "$EXPECTED" ]; then
    fail "package SHA-256 mismatch"
fi

printf 'Verified %s (%s)\n' "$PACKAGE" "$EXPECTED"
DEBIAN_FRONTEND=noninteractive apt-get install -y "$WORKDIR/$PACKAGE"
systemctl is-enabled wb-umec-mqtt-v3-agent.service >/dev/null
systemctl is-active wb-umec-mqtt-v3-agent.service >/dev/null
printf '\nInstalled WB UMEC MQTT v3 Agent %s.\n' "$VERSION"
printf 'Open Wiren Board HomeUI -> Integrations -> UMEC MQTT v3.\n'
