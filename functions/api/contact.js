// Cloudflare Pages Function: POST /api/contact sends the website form through the DayStar mail service
// (api-mail.daystardigital.co): saved first, then emailed with Amazon SES from forms@mail.daystardigital.co,
// with Reply-To set to the visitor's email so the business can just press Reply.
// Made by scripts/forms-starter.mjs in daystar-site. Connect it on the DayStar dashboard: SEO Dashboard > Forms > Save and connect.
// GET /api/contact tells the dashboard which sender this deploy uses, and a short fingerprint of its key (never the key).

import { sendForm } from "../_shared/dsform.js";

const SITE = "keepitlocaltn";
const FORM = "Keep It Local TN form";
const PHONE = "(629) 296-7424";

const EMAIL = /^[^\s@<>",;]+@[^\s@<>",;]+\.[^\s@<>",;]+$/;
const TRAPS = ["website", "company_website", "_gotcha", "botcheck", "honeypot"];
const SKIP = /^(cf-turnstile-response|g-recaptcha-response|redirect|_next|_subject|access_key|form|site)$/;
const line = (s, max) => String(s ?? "").replace(/[\r\n]+/g, " ").trim().slice(0, max);
// 500 on failure, never 502/504/520-527: Cloudflare swaps those for its own error page.
const json = (obj, status = 200) => Response.json(obj, { status, headers: { "Cache-Control": "no-store" } });

const REPO = "daystardigitalllc/keep-it-local-tn";
const LOGO_EXT = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif", "image/svg+xml": "svg" };

// Commit the uploaded logo into the repo (assets/logos/uploads/) through the GitHub API.
// Needs the KILT_GITHUB_TOKEN secret (fine-grained, this repo only, Contents read/write).
// Returns the repo path, or "" when the token is missing or GitHub refuses, so the caller
// falls back to the small-file / note behavior. Never throws.
async function saveLogo(env, b64, fileName, mime, label) {
  const token = env.KILT_GITHUB_TOKEN || "";
  const ext = LOGO_EXT[String(mime).toLowerCase()] || String(fileName).split(".").pop().toLowerCase();
  if (!token || !Object.values(LOGO_EXT).includes(ext)) return "";
  const slug = String(label).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "logo";
  const path = `assets/logos/uploads/${slug}-${Date.now().toString(36)}.${ext}`;
  try {
    const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${path}`, {
      method: "PUT",
      headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "User-Agent": "kilt-form-uploads", "Content-Type": "application/json" },
      body: JSON.stringify({ message: `Form logo upload: ${slug}`, content: b64, branch: "main" }),
    });
    if (r.ok) return path;
    console.error("GitHub logo save failed:", r.status);
  } catch (e) { console.error("GitHub logo save error:", String(e)); }
  return "";
}

async function keyid(secret) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("dsform-keyid|" + secret));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 12);
}

export async function onRequestGet({ env }) {
  const secret = env.DS_LEAD_SECRET || "";
  return json({ sender: "daystar", via: "api-mail", site: SITE, ready: secret.length >= 32, ...(secret ? { keyid: await keyid(secret) } : {}) });
}

export async function onRequestPost({ request, env }) {
  let d;
  try {
    const type = request.headers.get("Content-Type") || "";
    d = type.includes("application/json") ? await request.json() : Object.fromEntries(await request.formData());
  } catch { return json({ ok: false, error: "Bad request" }, 400); }
  if (!d || typeof d !== "object") return json({ ok: false, error: "Bad request" }, 400);

  // Hidden trap field: real visitors never fill it. A bot is told it worked.
  if (TRAPS.some((k) => d[k])) return json({ ok: true });

  const name = line(d.name || [d.first_name, d.last_name].filter(Boolean).join(" "), 120);
  const email = line(d.email, 190);
  const phone = line(d.phone, 40);
  const message = String(d.message ?? "").trim().slice(0, 4000);
  if (!name) return json({ ok: false, error: "Please enter your name." }, 400);
  if (!EMAIL.test(email)) return json({ ok: false, error: "Please enter a valid email address." }, 400);
  if (phone && phone.replace(/\D/g, "").length < 7) return json({ ok: false, error: "Please check the phone number." }, 400);

  const fields = { name, email, ...(phone ? { phone } : {}) };
  let extra = 0;
  for (const [k, v] of Object.entries(d)) {
    if (k in fields || ["first_name", "last_name", "message", "logo_data", "logo_name", "logo_type", ...TRAPS].includes(k) || SKIP.test(k) || extra >= 20) continue;
    const value = line(v, 500);
    if (value && /^[a-z0-9_\-]{1,40}$/i.test(k)) { fields[k] = value; extra++; }
  }
  if (message) fields.message = message;

  // Optional logo upload from the claim / add-business forms: the browser
  // shrinks the image and sends it as base64. The mail service cuts every
  // field at 500 chars when it renders the email (verified Dec 18, 2026:
  // a PNG arrived truncated at exactly 500 base64 chars), so only a tiny
  // file can ride in logo_data. Anything bigger becomes a plain note in
  // the email instead of a silently corrupted file.
  if (typeof d.logo_data === "string" && /^[A-Za-z0-9+/]+={0,2}$/.test(d.logo_data) && d.logo_data.length <= 400000) {
    fields.logo_name = line(d.logo_name, 80);
    fields.logo_type = line(d.logo_type, 40);
    const saved = await saveLogo(env, d.logo_data, fields.logo_name, fields.logo_type, line(d.business || d.business_name || name, 60));
    if (saved) {
      fields.logo = `saved to the repo at ${saved}`;
      fields.logo_path = saved;
    } else if (d.logo_data.length <= 490) {
      fields.logo = "attached (base64 in logo_data)";
      fields.logo_data = d.logo_data;
    } else {
      fields.logo = "Owner attached a logo file with the form, but it is too large to travel through the form email. Ask them to email the file to claims@keepitlocaltn.com.";
    }
  }

  const ds = await sendForm(env, request, SITE, line(d.form, 80) || FORM, fields);
  if (ds.delivered) return json({ ok: true });
  console.error("DayStar mail service did not take the form:", ds.why);
  return json({ ok: false, error: `Sorry, the message did not go through. Please call ${PHONE}.`, phone: PHONE }, 500);
}

export async function onRequest() {
  return json({ ok: false, error: "Method not allowed" }, 405);
}
