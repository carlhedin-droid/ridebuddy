// Cloudflare Pages Function: /api/vehicle?trip=<GTFS trip_id>
// Hämtar SL:s GPS-positioner (GTFS-RT VehiclePositions via Trafiklab), cachar flödet en kort stund
// så att gratiskvoten räcker, och returnerar positionen för den efterfrågade turen.
// Kräver miljövariabeln TRAFIKLAB_RT_KEY (nyckel för "GTFS Regional Realtime").

const FEED = "https://opendata.samtrafiken.se/gtfs-rt/sl/VehiclePositions.pb?key=";
const TTL = 15;   // sekunder

const json = (o, status = 200, maxAge = 5) => new Response(JSON.stringify(o), {
  status, headers: {"content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=" + maxAge}
});

async function getFeed(env, ctx){
  const cache = caches.default;
  const key = new Request("https://busbuddy.internal/vp.pb");
  const hit = await cache.match(key);
  if(hit) return new Uint8Array(await hit.arrayBuffer());
  const r = await fetch(FEED + encodeURIComponent(env.TRAFIKLAB_RT_KEY), {headers: {"accept-encoding": "gzip"}});
  if(!r.ok) throw new Error("Trafiklab " + r.status);
  const buf = await r.arrayBuffer();
  ctx.waitUntil(cache.put(key, new Response(buf, {headers: {"cache-control": "public, max-age=" + TTL}})));
  return new Uint8Array(buf);
}

// ---- Minimal protobuf-läsare (bara det GTFS-RT behöver) ----
function varint(b, p){
  let v = 0, mul = 1, x;
  do { x = b[p.i++]; v += (x & 0x7f) * mul; mul *= 128; } while(x & 0x80);
  return v;
}
// Går igenom fälten i b[start, end) och anropar fn(fält, wiretyp, start, slut, värde).
function fields(b, start, end, fn){
  const p = {i: start};
  while(p.i < end){
    const tag = varint(b, p), f = Math.floor(tag / 8), w = tag & 7;
    if(w === 0){ const v = varint(b, p); fn(f, w, 0, 0, v); }
    else if(w === 1){ fn(f, w, p.i, p.i + 8); p.i += 8; }
    else if(w === 2){ const n = varint(b, p); fn(f, w, p.i, p.i + n); p.i += n; }
    else if(w === 5){ fn(f, w, p.i, p.i + 4); p.i += 4; }
    else throw new Error("wiretyp " + w);
  }
}
const dec = new TextDecoder();
const str = (b, s, e) => dec.decode(b.subarray(s, e));
const f32 = (b, s) => new DataView(b.buffer, b.byteOffset + s, 4).getFloat32(0, true);

function parseVehicle(b, s, e){
  const v = {};
  fields(b, s, e, (f, w, a, z, val) => {
    if(f === 1 && w === 2) fields(b, a, z, (g, w2, a2, z2) => {
      if(w2 !== 2) return;
      if(g === 1) v.trip = str(b, a2, z2); else if(g === 3) v.date = str(b, a2, z2); else if(g === 5) v.route = str(b, a2, z2);
    });
    else if(f === 2 && w === 2) fields(b, a, z, (g, w2, a2) => {
      if(w2 !== 5) return;
      if(g === 1) v.lat = f32(b, a2); else if(g === 2) v.lon = f32(b, a2); else if(g === 3) v.bearing = f32(b, a2); else if(g === 5) v.speed = f32(b, a2);
    });
    else if(f === 5 && w === 0) v.ts = val;
    else if(f === 7 && w === 2) v.stop = str(b, a, z);
    else if(f === 8 && w === 2) fields(b, a, z, (g, w2, a2, z2) => { if(g === 1 && w2 === 2) v.id = str(b, a2, z2); });
  });
  return v;
}

export async function onRequestGet(context){
  const {request, env} = context;
  const url = new URL(request.url);
  if(!env.TRAFIKLAB_RT_KEY) return json({error: "nokey"}, 500, 0);
  const trips = (url.searchParams.get("trip") || "").split(",").filter(t => /^[\w.:-]{1,40}$/.test(t)).slice(0, 4);
  const debug = url.searchParams.get("debug") === "1";
  if(!trips.length && !debug) return json({error: "trip"}, 400, 0);
  let b;
  try { b = await getFeed(env, context); }
  catch(e){ return json({error: String(e.message || e)}, 502, 0); }

  // Leta upp turens id direkt i bytes (snålt med CPU) och avkoda bara de poster som träffas.
  const enc = new TextEncoder(), hits = [];
  for(const t of trips){
    const pat = enc.encode(t), n = pat.length, first = pat[0];
    for(let i = b.indexOf(first); i !== -1 && i <= b.length - n; i = b.indexOf(first, i + 1)){
      let k = 1; while(k < n && b[i + k] === pat[k]) k++;
      if(k === n) hits.push(i);
    }
  }
  const found = {}, sample = [];
  let feedTs = 0, count = 0;
  fields(b, 0, b.length, (f, w, s, e) => {
    if(f === 1 && w === 2) fields(b, s, e, (g, w2, a, z, val) => { if(g === 3 && w2 === 0) feedTs = val; });
    if(f !== 2 || w !== 2) return;
    count++;
    const want = hits.some(i => i >= s && i < e) || (debug && sample.length < 5);
    if(!want) return;
    fields(b, s, e, (g, w2, a, z) => {
      if(g !== 4 || w2 !== 2) return;
      const v = parseVehicle(b, a, z);
      if(debug && sample.length < 5) sample.push(v);
      if(v.trip && trips.includes(v.trip) && v.lat) found[v.trip] = v;
    });
  });
  const out = {feedTs, now: Math.floor(Date.now() / 1000), vehicles: found};
  if(debug){ out.count = count; out.sample = sample; }
  return json(out);
}
