import {mount} from "./entry.js";

const root = document.getElementById("umec-integration");
const apiBase = new URL("./api/", document.baseURI);

async function request(method, path, body) {
  const headers = {Accept: "application/json", "X-Umec-Request": "1"};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(new URL(path.slice(1), apiBase), {
    method,
    credentials: "same-origin",
    redirect: "error",
    cache: "no-store",
    headers,
    ...(body === undefined ? {} : {body: JSON.stringify(body)})
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(new Error("Request failed"), payload.error, {status: response.status});
  return payload;
}

const api = {
  get: path => request("GET", path),
  post: (path, data) => request("POST", path, data),
  put: (path, data) => request("PUT", path, data)
};

api.get("/context").then(({role}) => {
  if (!["user", "operator", "admin"].includes(role)) throw new Error("Unknown HomeUI role");
  mount(root, {role, contractVersion: 1, api});
}).catch(error => {
  const status = root.querySelector("[role=status]");
  status.textContent = error.status === 401
    ? "Войдите в HomeUI и снова откройте UMEC MQTT v3."
    : "Интеграция UMEC MQTT v3 недоступна.";
  const home = document.createElement("a");
  home.href = "/";
  home.textContent = "Открыть HomeUI";
  root.append(home);
});
