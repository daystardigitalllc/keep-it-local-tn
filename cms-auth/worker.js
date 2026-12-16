// GitHub OAuth popup for the Keep It Local TN Decap CMS. See ADMIN.md.
const ADMIN_ORIGINS = {
  "keepitlocaltn.com": "https://keepitlocaltn.com",
  "www.keepitlocaltn.com": "https://www.keepitlocaltn.com",
};
const COOKIE_NAME = "__Host-kilt_oauth";
const COOKIE_FLAGS = "Path=/; Secure; HttpOnly; SameSite=Lax";

function oauthResponse(body, status, headers = {}) {
  return new Response(body, {
    status,
    headers: {
      "Cache-Control": "no-store",
      "Referrer-Policy": "no-referrer",
      "X-Content-Type-Options": "nosniff",
      "X-Robots-Tag": "noindex",
      ...headers,
    },
  });
}

function popupResponse(origin, outcome, payload) {
  const nonce = crypto.randomUUID();
  const message = JSON.stringify(
    "authorization:github:" + outcome + ":" + JSON.stringify(payload)
  ).replace(/</g, "\\u003c");
  return oauthResponse(`<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Keep It Local TN Sign-in</title></head>
<body>
<p>Return to the Keep It Local TN admin to continue sign-in.</p>
<script nonce="${nonce}">
  const adminOrigin = ${JSON.stringify(origin)};
  const openerWindow = window.opener;
  if (openerWindow) {
    window.addEventListener("message", function receive(event) {
      if (event.source !== openerWindow || event.origin !== adminOrigin ||
          event.data !== "authorizing:github") return;
      window.removeEventListener("message", receive);
      openerWindow.postMessage(${message}, adminOrigin);
    });
    openerWindow.postMessage("authorizing:github", adminOrigin);
  }
</script>
</body>
</html>`, 200, {
    "Content-Type": "text/html; charset=utf-8",
    "Content-Security-Policy": `default-src 'none'; script-src 'nonce-${nonce}'; frame-ancestors 'none'; base-uri 'none'`,
    "Set-Cookie": `${COOKIE_NAME}=; Max-Age=0; ${COOKIE_FLAGS}`,
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return oauthResponse("Method not allowed.", 405, { Allow: "GET" });
    if (url.pathname !== "/auth" && url.pathname !== "/callback") {
      return oauthResponse("Page not found.", 404);
    }
    if (!env.GITHUB_CLIENT_ID || !env.GITHUB_CLIENT_SECRET) {
      return oauthResponse("GitHub sign-in is pending configuration.", 503);
    }
    const redirectUri = url.origin + "/callback";
    if (url.pathname === "/auth") {
      const site = url.searchParams.get("site_id");
      if (!Object.hasOwn(ADMIN_ORIGINS, site) || url.searchParams.get("provider") !== "github") {
        return oauthResponse("Unsupported admin site.", 400);
      }
      const state = crypto.randomUUID();
      const authorize = new URL("https://github.com/login/oauth/authorize");
      authorize.search = new URLSearchParams({
        client_id: env.GITHUB_CLIENT_ID,
        redirect_uri: redirectUri,
        scope: "public_repo",
        state,
      });
      return oauthResponse(null, 302, {
        Location: authorize.toString(),
        "Set-Cookie": `${COOKIE_NAME}=${state}|${site}; Max-Age=600; ${COOKIE_FLAGS}`,
      });
    }

    const cookie = (request.headers.get("Cookie") || "")
      .split(";")
      .map(part => part.trim())
      .find(part => part.startsWith(COOKIE_NAME + "="));
    const [state, site] = (cookie || "").slice(COOKIE_NAME.length + 1).split("|");
    if (!state || state !== url.searchParams.get("state") || !Object.hasOwn(ADMIN_ORIGINS, site)) {
      return oauthResponse("Sign-in expired. Close this window and start again from the admin.", 400);
    }
    const origin = ADMIN_ORIGINS[site];
    const code = url.searchParams.get("code");
    if (!code) return popupResponse(origin, "error", { message: "GitHub sign-in was canceled." });

    try {
      const response = await fetch("https://github.com/login/oauth/access_token", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({
          client_id: env.GITHUB_CLIENT_ID,
          client_secret: env.GITHUB_CLIENT_SECRET,
          redirect_uri: redirectUri,
          code,
        }),
      });
      const token = await response.json();
      if (response.ok && token.access_token) {
        return popupResponse(origin, "success", { token: token.access_token, provider: "github" });
      }
    } catch {
      // The CMS receives a retryable error if GitHub is unavailable.
    }
    return popupResponse(origin, "error", { message: "GitHub sign-in failed. Try again from the admin." });
  },
};
