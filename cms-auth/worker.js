// Keep It Local TN - Decap CMS GitHub OAuth proxy (Cloudflare Worker)
//
// Deploy: Cloudflare dashboard -> Workers & Pages -> Create Worker,
// name it "kilt-cms-auth", paste this file, then add two variables
// under Settings -> Variables and Secrets:
//   GITHUB_CLIENT_ID     (from the GitHub OAuth App)
//   GITHUB_CLIENT_SECRET (secret type; from the GitHub OAuth App)
// Full steps in ADMIN.md.
//
// Routes:
//   GET /auth     -> redirects to GitHub's authorize page
//   GET /callback -> exchanges the code for a token and hands it
//                    back to the Decap window (postMessage handshake)

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/auth") {
      const redirectUri = url.origin + "/callback";
      const authorize = new URL("https://github.com/login/oauth/authorize");
      authorize.searchParams.set("client_id", env.GITHUB_CLIENT_ID);
      authorize.searchParams.set("redirect_uri", redirectUri);
      authorize.searchParams.set("scope", "repo,user");
      return Response.redirect(authorize.toString(), 302);
    }

    if (url.pathname === "/callback") {
      const code = url.searchParams.get("code");
      if (!code) {
        return new Response("Missing OAuth code.", { status: 400 });
      }
      const tokenResponse = await fetch(
        "https://github.com/login/oauth/access_token",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
          },
          body: JSON.stringify({
            client_id: env.GITHUB_CLIENT_ID,
            client_secret: env.GITHUB_CLIENT_SECRET,
            code: code,
          }),
        }
      );
      const tokenData = await tokenResponse.json();
      if (!tokenData.access_token) {
        return new Response(
          "GitHub token exchange failed: " +
            (tokenData.error_description || tokenData.error || "unknown error"),
          { status: 401 }
        );
      }
      const payload = JSON.stringify({
        token: tokenData.access_token,
        provider: "github",
      });
      const page = `<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Signing in...</title></head>
<body>
<p>Signing you in to the Keep It Local TN admin...</p>
<script>
  var payload = ${payload};
  function receiveMessage(e) {
    window.opener.postMessage(
      "authorization:github:success:" + JSON.stringify(payload),
      e.origin
    );
  }
  window.addEventListener("message", receiveMessage, false);
  window.opener.postMessage("authorizing:github", "*");
</script>
</body></html>`;
      return new Response(page, {
        headers: { "Content-Type": "text/html; charset=utf-8" },
      });
    }

    return new Response("Keep It Local TN CMS auth service.", { status: 200 });
  },
};
