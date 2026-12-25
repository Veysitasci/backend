/**
 * Cloudflare Worker Reverse Proxy ($0 / 100,000 requests/day free)
 * Routes custom domain `https://api.fikirogrencitoplulugu.org.tr/*`
 *   -> `https://veysitasci-fikir-backend.hf.space/*`
 *
 * Supports BOTH Public and Private Hugging Face Spaces without breaking user JWT Authorization headers!
 *
 * Cloudflare Worker Secrets / Env Vars:
 *   HF_SPACE_ORIGIN  = "https://veysitasci-fikir-backend.hf.space"
 *   HF_SPACE_TOKEN   = "" (leave empty if Space is Public; set Read HF token if Space is Private)
 */
export default {
  async fetch(request, env) {
    const origin = (env.HF_SPACE_ORIGIN || 'https://veysitasci-fikir-backend.hf.space').replace(/\/$/, '');
    const incomingUrl = new URL(request.url);
    const targetUrl = `${origin}${incomingUrl.pathname}${incomingUrl.search}`;

    const headers = new Headers(request.headers);
    headers.set('X-Forwarded-Host', incomingUrl.host);
    headers.set('X-Forwarded-Proto', 'https');
    headers.delete('host');

    // If Space is Private, preserve client's JWT in X-User-Authorization and authenticate to HF edge
    if (env.HF_SPACE_TOKEN) {
      const userAuth = headers.get('Authorization');
      if (userAuth) {
        headers.set('X-User-Authorization', userAuth);
      }
      headers.set('Authorization', `Bearer ${env.HF_SPACE_TOKEN}`);
    }

    const upstreamReq = new Request(targetUrl, {
      method: request.method,
      headers,
      body: request.method === 'GET' || request.method === 'HEAD' ? undefined : request.body,
      redirect: 'manual',
    });

    const upstreamResp = await fetch(upstreamReq);
    const respHeaders = new Headers(upstreamResp.headers);
    return new Response(upstreamResp.body, {
      status: upstreamResp.status,
      statusText: upstreamResp.statusText,
      headers: respHeaders,
    });
  },
};
