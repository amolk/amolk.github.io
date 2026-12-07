// Static Assets handles ordinary requests. MP4 and dispatch MP3 requests run here
// so they can answer byte ranges, which video and audio seeking need.
const AUDIO_PREFIX = "/singularity/dispatches-from-the-tails/audio/";

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (env.AUDIO && path.startsWith(AUDIO_PREFIX)) {
      const fromBucket = await audio(request, env.AUDIO, path.slice(AUDIO_PREFIX.length));
      if (fromBucket) return fromBucket;
    }
    return ranged(request, env);
  },
};

// Dispatch audio lives in the R2 bucket bound as AUDIO, keyed by file name
// ("bench.mp3"). Returns null when the bucket has no such file, so a file still
// shipped with the static assets keeps working.
async function audio(request, bucket, key) {
  if (request.method !== "GET" && request.method !== "HEAD") return null;
  const meta = await bucket.head(key);
  if (!meta) return null;
  const size = meta.size;
  const headers = new Headers();
  meta.writeHttpMetadata(headers);
  headers.set("Content-Type", "audio/mpeg");
  headers.set("ETag", meta.httpEtag);
  headers.set("Accept-Ranges", "bytes");
  headers.set("Cache-Control", "public, max-age=3600");
  if (request.method === "HEAD") {
    headers.set("Content-Length", String(size));
    return new Response(null, { status: 200, headers });
  }

  const range = byteRange(request.headers.get("Range"), size);
  if (range === "unsatisfiable") {
    headers.set("Content-Range", `bytes */${size}`);
    return new Response(null, { status: 416, headers });
  }
  if (!range) {
    const object = await bucket.get(key);
    if (!object) return null;
    headers.set("Content-Length", String(size));
    return new Response(object.body, { status: 200, headers });
  }
  const [start, end] = range;
  const object = await bucket.get(key, { range: { offset: start, length: end - start + 1 } });
  if (!object) return null;
  headers.set("Content-Range", `bytes ${start}-${end}/${size}`);
  headers.set("Content-Length", String(end - start + 1));
  return new Response(object.body, { status: 206, headers });
}

// One "bytes=a-b", "bytes=a-" or "bytes=-n" range as [start, end], inclusive.
// Returns null to send the whole file (no header, or a form this does not handle).
function byteRange(header, size) {
  const m = /^bytes=(\d*)-(\d*)$/.exec(header?.trim() ?? "");
  if (!m || (m[1] === "" && m[2] === "")) return null;
  let start, end;
  if (m[1] === "") {
    const n = Number(m[2]);
    if (n === 0) return "unsatisfiable";
    start = Math.max(0, size - n); end = size - 1;
  } else {
    start = Number(m[1]); end = m[2] === "" ? size - 1 : Math.min(Number(m[2]), size - 1);
  }
  if (start >= size || start > end) return "unsatisfiable";
  return [start, end];
}

// Static assets answer only whole files, so ranges come from the Cache API.
async function ranged(request, env) {
  const asset = await env.ASSETS.fetch(request);
  const etag = asset.headers.get("ETag");
  const ifRange = request.headers.get("If-Range");
  if (
    request.method !== "GET" ||
    !request.headers.has("Range") ||
    asset.status !== 200 ||
    !etag ||
    request.headers.has("Authorization") ||
    (ifRange && ifRange !== etag)
  ) {
    return asset;
  }

  // The asset ETag changes on upload, so a deployment never reuses old video.
  const key = new URL(request.url);
  key.searchParams.set("__asset_etag", etag);
  const rangeRequest = new Request(key, request);
  const cache = caches.default;
  let hit = await cache.match(rangeRequest);
  if (hit) {
    await asset.body?.cancel();
  } else {
    const stored = new Response(asset.body, asset);
    stored.headers.set("Cache-Control", "public, max-age=86400");
    stored.headers.set("Accept-Ranges", "bytes");
    await cache.put(new Request(key), stored);
    hit = await cache.match(rangeRequest);
  }
  if (!hit) return env.ASSETS.fetch(request);
  const response = new Response(hit.body, hit);
  response.headers.set("Cache-Control", "public, max-age=0, must-revalidate");
  return response;
}
