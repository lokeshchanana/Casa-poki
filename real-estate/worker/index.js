/**
 * Cloudflare Worker for lokeshchanana.com
 * - Zero-spend guarded: Static Assets (unlimited free), R2 cached aggressively at edge,
 *   KV used strictly for outage-safe /api/contact lead queueing with hard daily write cap.
 */

const SECURITY_HEADERS = {
  'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'SAMEORIGIN',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'geolocation=(self), microphone=(), camera=()',
};

const CONTENT_TYPES = {
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.mov': 'video/quicktime',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.webp': 'image/webp',
  '.avif': 'image/avif',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.json': 'application/json; charset=utf-8',
};

function guessContentType(key) {
  const lower = key.toLowerCase();
  const dot = lower.lastIndexOf('.');
  if (dot === -1) return 'application/octet-stream';
  return CONTENT_TYPES[lower.slice(dot)] || 'application/octet-stream';
}

function withSecurityHeaders(response, extraHeaders = {}) {
  const headers = new Headers(response.headers);
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) {
    headers.set(k, v);
  }
  for (const [k, v] of Object.entries(extraHeaders)) {
    headers.set(k, v);
  }
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

async function handleContactPost(request, env) {
  const maxBytes = parseInt(env.MAX_CONTACT_BYTES || '16384', 10);
  const contentLength = parseInt(request.headers.get('content-length') || '0', 10);
  if (contentLength > maxBytes) {
    return withSecurityHeaders(
      new Response(JSON.stringify({ ok: false, error: 'Payload too large' }), {
        status: 413,
        headers: { 'Content-Type': 'application/json' },
      })
    );
  }

  const rawBody = await request.text();
  if (rawBody.length > maxBytes) {
    return withSecurityHeaders(
      new Response(JSON.stringify({ ok: false, error: 'Payload too large' }), {
        status: 413,
        headers: { 'Content-Type': 'application/json' },
      })
    );
  }

  const webhookUrl = env.CONTACT_WEBHOOK_URL || 'https://agents.lokeshchanana.com/webhook/website-contact';
  const forwardHeaders = {
    'Content-Type': request.headers.get('content-type') || 'application/json',
    'X-Forwarded-For': request.headers.get('cf-connecting-ip') || '',
    'CF-Connecting-IP': request.headers.get('cf-connecting-ip') || '',
    'User-Agent': request.headers.get('user-agent') || 'lokeshchanana-worker',
  };

  try {
    const upstream = await fetch(webhookUrl, {
      method: 'POST',
      headers: forwardHeaders,
      body: rawBody,
      signal: AbortSignal.timeout(8000),
    });
    if (upstream.status < 500 && upstream.status !== 429) {
      const respBody = await upstream.text();
      return withSecurityHeaders(
        new Response(respBody, {
          status: upstream.status,
          headers: {
            'Content-Type': upstream.headers.get('content-type') || 'application/json',
          },
        })
      );
    }
  } catch (_err) {
    // Home origin unreachable or timed out -> fall through to KV lead queue
  }

  // Zero-spend KV write guard (hard daily cap well below 1,000/day Free Tier)
  const maxDailyWrites = parseInt(env.MAX_DAILY_KV_WRITES || '200', 10);
  const dayKey = new Date().toISOString().slice(0, 10);
  const counterKey = `meta:kv_writes:${dayKey}`;
  try {
    const currentStr = await env.LEAD_FALLBACK_KV.get(counterKey);
    const current = currentStr ? parseInt(currentStr, 10) : 0;
    if (current < maxDailyWrites) {
      const leadKey = `lead:${new Date().toISOString()}:${crypto.randomUUID()}`;
      const record = {
        received_at: new Date().toISOString(),
        ip: request.headers.get('cf-connecting-ip') || '',
        body: rawBody,
      };
      await env.LEAD_FALLBACK_KV.put(leadKey, JSON.stringify(record), {
        expirationTtl: 60 * 60 * 24 * 30, // 30 days
      });
      await env.LEAD_FALLBACK_KV.put(counterKey, String(current + 1), {
        expirationTtl: 60 * 60 * 48, // 48 hours
      });
      return withSecurityHeaders(
        new Response(
          JSON.stringify({
            ok: true,
            queued: true,
            message: 'Thank you! Your message has been received and saved safely.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } }
        )
      );
    }
  } catch (_kvErr) {
    // Never throw unhandled errors
  }

  return withSecurityHeaders(
    new Response(
      JSON.stringify({
        ok: false,
        error: 'Contact service temporarily busy. Please call or text (801) 860-1052.',
      }),
      { status: 503, headers: { 'Content-Type': 'application/json' } }
    )
  );
}

async function handleR2Get(request, env, ctx, objectKey, cacheControl) {
  const cache = caches.default;
  const cacheKey = new Request(request.url, { method: 'GET' });
  const cached = await cache.match(cacheKey);
  if (cached) {
    return withSecurityHeaders(cached);
  }

  const obj = await env.MEDIA_BUCKET.get(objectKey);
  if (!obj) {
    return null;
  }

  const headers = new Headers();
  obj.writeHttpMetadata(headers);
  if (!headers.get('Content-Type')) {
    headers.set('Content-Type', guessContentType(objectKey));
  }
  headers.set('Cache-Control', cacheControl);
  headers.set('ETag', obj.httpEtag);

  const response = withSecurityHeaders(
    new Response(obj.body, { status: 200, headers })
  );
  ctx.waitUntil(cache.put(cacheKey, response.clone()));
  return response;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const { pathname, hostname } = url;

    // Clean 301 redirect for www. and http:// on production domain (NO x-robots-tag: noindex!)
    if (
      hostname === 'www.lokeshchanana.com' ||
      (hostname === 'lokeshchanana.com' && url.protocol === 'http:')
    ) {
      return Response.redirect(`https://lokeshchanana.com${pathname}${url.search}`, 301);
    }

    // Permanently removed /open-house* (moved to checkin.lokeshchanana.com)
    if (pathname === '/open-house' || pathname.startsWith('/open-house/')) {
      return withSecurityHeaders(
        new Response('410 Gone', {
          status: 410,
          headers: {
            'Content-Type': 'text/plain; charset=utf-8',
            'X-Robots-Tag': 'noindex, nofollow',
          },
        })
      );
    }

    // Outage-safe contact form proxy
    if (pathname === '/api/contact' && request.method === 'POST') {
      return handleContactPost(request, env);
    }

    // R2-backed live media (/reels/*) with aggressive 7-day edge cache
    if (pathname.startsWith('/reels/') && (request.method === 'GET' || request.method === 'HEAD')) {
      const key = pathname.replace(/^\/+/, '');
      const r2Resp = await handleR2Get(
        request,
        env,
        ctx,
        key,
        'public, max-age=604800, immutable'
      );
      if (r2Resp) return r2Resp;
      return withSecurityHeaders(
        new Response('Not found', {
          status: 404,
          headers: {
            'Content-Type': 'text/plain; charset=utf-8',
            'Cache-Control': 'public, max-age=3600',
          },
        })
      );
    }

    // R2-backed synced JSON feeds (5-min edge cache, fallback to static asset)
    if (
      (pathname === '/instagram_reels.json' ||
        pathname === '/rezen_track_record.json' ||
        pathname === '/market_data.json') &&
      (request.method === 'GET' || request.method === 'HEAD')
    ) {
      const key = pathname.replace(/^\/+/, '');
      const r2Resp = await handleR2Get(request, env, ctx, key, 'public, max-age=300');
      if (r2Resp) return r2Resp;
    }

    // Static assets (dist/) — unlimited free on Cloudflare Workers
    const assetResp = await env.ASSETS.fetch(request);

    // Ensure PDFs always revalidate
    if (pathname.toLowerCase().endsWith('.pdf')) {
      return withSecurityHeaders(assetResp, {
        'Cache-Control': 'no-cache, must-revalidate',
      });
    }

    return withSecurityHeaders(assetResp);
  },
};
