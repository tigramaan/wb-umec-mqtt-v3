const ACTIVE_PROVISIONING_STATES = new Set([
  "discovering",
  "authorizing",
  "awaiting_user",
  "authorized",
  "exchanging",
  "mqtt_connecting"
]);

const IDENTITY_STATES = new Set([
  "connected",
  "connected_manual_or_imported",
  "provisioned"
]);

const TERMINAL_ERROR_STATES = new Set(["access_denied", "expired", "failed"]);

export const STEP_KEYS = [
  "platformStage",
  "provisioningApprovalStage",
  "mqttStage",
  "inventoryStage"
];

export function deriveUiState({provisioning, status, config}) {
  const p = provisioning || {};
  const runtime = status || {};
  const identityInstalled = Boolean(config?.platform?.provisioned)
    || IDENTITY_STATES.has(p.state)
    || Boolean(runtime.platformMqttConnected);
  const terminalError = Boolean(p.errorCode) || TERMINAL_ERROR_STATES.has(p.state);

  if (identityInstalled) {
    if (runtime.platformMqttConnected && p.state !== "mqtt_connecting") {
      return flow("connected", "connected", 4, true, false);
    }
    if (p.state === "mqtt_connecting") {
      if (runtime.platformMqttConnected) return flow("inventory", "connecting", 3, true, true);
      return flow("mqtt", "connecting", 2, true, true);
    }
    if (runtime.platformMqttConnected) return flow("connected", "connected", 4, true, false);
    return flow("offline", "offline", 4, true, false);
  }

  if (terminalError) return flow("error", "error", 0, false, false);
  if (p.state === "discovering" || p.state === "authorizing") {
    return flow("requesting_code", "connecting", 0, false, true);
  }
  if (p.state === "awaiting_user") {
    return flow("awaiting_approval", "connecting", 1, false, true);
  }
  if (p.state === "authorized" || p.state === "exchanging") {
    return flow("profile", "connecting", 1, false, true);
  }
  if (p.state === "mqtt_connecting") {
    if (runtime.platformMqttConnected) return flow("inventory", "connecting", 3, false, true);
    return flow("mqtt", "connecting", 2, false, true);
  }
  return flow("unconfigured", "unconfigured", 0, false, false);
}

function flow(phase, connection, activeStep, identityInstalled, poll) {
  return {phase, connection, activeStep, identityInstalled, poll};
}

export function progressState(flowState, index) {
  if (flowState.phase === "connected" || flowState.phase === "offline") return "complete";
  if (index < flowState.activeStep) return "complete";
  if (index === flowState.activeStep) return "current";
  return "pending";
}

export function provisioningStatusKey(flowState) {
  return {
    unconfigured: "statusUnconfigured",
    requesting_code: "statusConnecting",
    awaiting_approval: "provisioningAwaiting",
    profile: "provisioningProfileStage",
    mqtt: "mqttStage",
    inventory: "inventoryStage",
    connected: "statusConnected",
    offline: "statusOffline",
    error: "statusError"
  }[flowState.phase] || "statusError";
}

export function shouldPoll(flowState) {
  return flowState.poll;
}

export function pollDelay(provisioning) {
  return provisioning?.userCode ? 3000 : 1000;
}

export function canonicalAssetUrl(provisioning, config) {
  const candidate = provisioning?.assetUrl;
  if (typeof candidate !== "string" || candidate.length > 2048) return null;
  try {
    const url = new URL(candidate);
    if (url.protocol !== "https:" || url.username || url.password) return null;
    const platform = platformOrigin(config);
    if (platform && url.origin !== platform.origin) return null;
    return url.toString();
  } catch (_error) {
    return null;
  }
}

export function activationHref(provisioning) {
  if (!provisioning?.activationUrl || !provisioning?.userCode) return null;
  try {
    const url = new URL(provisioning.activationUrl);
    if (url.protocol !== "https:") return null;
    url.searchParams.set("user_code", provisioning.userCode);
    return url.toString();
  } catch (_error) {
    return null;
  }
}

export function platformOriginValue(config) {
  return platformOrigin(config)?.toString().replace(/\/$/, "") || "https://iot.umec.space";
}

function platformOrigin(config) {
  const platform = config?.platform || {};
  const host = typeof platform.host === "string" ? platform.host.trim() : "";
  const placeholder = !host
    || host === "127.0.0.1"
    || host === "localhost"
    || platform.tenant === "unconfigured"
    || platform.device_id === "unconfigured";
  const value = placeholder ? "https://iot.umec.space" : (/^https?:\/\//.test(host) ? host : `https://${host}`);
  try {
    const url = new URL(value);
    if (url.protocol !== "https:") return null;
    return new URL(url.origin);
  } catch (_error) {
    return null;
  }
}

export function interpolate(template, values) {
  return Object.entries(values).reduce(
    (text, [key, value]) => text.replace(`{${key}}`, String(value)),
    template
  );
}

export function isActiveProvisioningState(state) {
  return ACTIVE_PROVISIONING_STATES.has(state);
}
