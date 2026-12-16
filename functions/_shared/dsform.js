// DayStar Digital: send a website form through the DayStar mail service (saved first, then mailed with Amazon SES).
// Copy to functions/_shared/dsform.js on a Cloudflare Pages site. Needs only the DS_LEAD_SECRET variable (the same one the lead counter uses);
// the site's short name (set on the dashboard's Forms page) is passed in by the caller.
// Returns { delivered: true } when DayStar has the message safely. When it returns { delivered: false } the caller must use its
// backup sender or tell the visitor to call: never report success for a message nobody holds.
const ENDPOINT = "https://api-mail.daystardigital.co/v1/form";
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const enc = (s) => new TextEncoder().encode(s);

export async function sendForm(env, request, site, form, data) {
  try {
    if (!env || !env.DS_LEAD_SECRET || !site) return { delivered: false, why: "not set up" };
    let page = "";
    try { page = new URL(request.headers.get("referer") || "").pathname; } catch {}
    const body = JSON.stringify({ site, t: Math.floor(Date.now() / 1000), form: String(form), page, data });
    const key = await crypto.subtle.importKey("raw", enc(env.DS_LEAD_SECRET), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    const sig = hex(await crypto.subtle.sign("HMAC", key, enc(body)));
    const res = await fetch(ENDPOINT, { method: "POST", headers: { "Content-Type": "application/json", "X-DS-Sig": sig }, body, signal: AbortSignal.timeout(12000) });
    const out = await res.json().catch(() => ({}));
    // "waiting" means DayStar saved it but cannot mail it yet: the caller should also send its backup.
    return res.ok && out.ok && (out.status === "sent" || out.status === "queued") ? { delivered: true, status: out.status } : { delivered: false, why: out.error || out.status || String(res.status) };
  } catch (e) {
    return { delivered: false, why: "unreachable" };
  }
}
