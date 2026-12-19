// All calls to the Python server live here.
async function request(url, options) {
  let res;
  try {
    res = await fetch(url, options);
  } catch {
    throw new Error("Cannot reach the server. Check that it is running and try again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail || "Something went wrong. Please try again.");
    err.starter = data.starter_questions;
    err.status = res.status;
    throw err;
  }
  return data;
}

const post = (url, body) =>
  request(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const p = (token) => `/api/p/${encodeURIComponent(token)}`;

export const getStatus = () => request("/api/status");
export const getExamples = () => request("/api/examples");
export const analyze = (projectType, messages, sources) => post("/api/analyze", { project_type: projectType, messages, sources });
export const getProject = (token) => request(p(token));
export const sendReply = (token, message, source = "typed") => post(`${p(token)}/reply`, { message, source });
export const saveAnswers = (token, answers) => post(`${p(token)}/answers`, { answers });
export const saveDecisions = (token, decisions, comments = {}) => post(`${p(token)}/assumptions`, { decisions, comments });
export const signOff = (token, name) => post(`${p(token)}/signoff`, { name, agree: true });
export const pdfUrl = (token) => `${p(token)}/pdf`;
export const verify = (fingerprint) => request(`/api/verify/${encodeURIComponent(fingerprint)}`);
export const selftest = () => request("/api/selftest");
export const proof = (body) => post("/api/proof", body);

export const preview = (projectType, message) => post("/api/preview", { project_type: projectType, message });
export const saveEstimate = (token, body) => post(`${p(token)}/estimate`, body);
export const choosePackage = (token, packageId) => post(`${p(token)}/package`, { package_id: packageId });
export const proofUrl = (token) => `${p(token)}/proof`;
export const getProofPack = (token) => request(`${p(token)}/proof`);
export const transcribe = (file) =>
  request("/api/transcribe", { method: "POST", headers: { "Content-Type": file.type || "application/octet-stream" }, body: file });

// Instant, then smarter: onProject runs once with the rule-engine brief and again when the AI's reading lands.
export async function analyzeStream(projectType, messages, sources, onProject) {
  let res;
  try {
    res = await fetch("/api/analyze/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project_type: projectType, messages, sources }),
    });
  } catch {
    throw new Error("Cannot reach the server. Check that it is running and try again.");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    const err = new Error(data.detail || "Something went wrong. Please try again.");
    err.starter = data.starter_questions;
    throw err;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      const name = /^event: (.*)$/m.exec(block)?.[1];
      const data = /^data: (.*)$/m.exec(block)?.[1];
      if (name === "project" && data) onProject(JSON.parse(data));
    }
  }
}
