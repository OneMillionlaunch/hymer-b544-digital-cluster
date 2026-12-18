// HymerNav – strežnik za prijave voznikov (Cloudflare Worker)
// Potrebuje KV vezavo z imenom REPORTS.
// Na naslovu "/" streže aplikacijo HymerNav (iz KV), na "/s/<id>" stran za deljenje, na "/api" stanje strežnika.
//
// GET  /reports                 -> seznam aktivnih prijav
// POST /reports                 {type, lat, lon, heading?}  -> nova prijava
// POST /reports/<id>/vote       {v: 1 | -1}   1 = še je, -1 = ni več
// GET  /cams, POST /cams {lat,lon,heading?,lim?}, POST /cams/<id>/delete  -> stalni radarji voznika

const TYPES = {
  policija: 60,   // minute veljavnosti
  radar:    60,
  nesreca:  120,
  zastoj:   45,
  nevarnost: 120,
  zapora:   240,
};
const KEY = "all";
const MAX = 500;

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
  "Access-Control-Max-Age": "86400",
};
const json = (data, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json", ...CORS } });

async function load(env) {
  const list = (await env.REPORTS.get(KEY, "json")) || [];
  const now = Date.now();
  return list.filter(r => r.exp > now && r.score > 0);
}
async function save(env, list) {
  await env.REPORTS.put(KEY, JSON.stringify(list.slice(-MAX)));
}

// zelo preprosta omejitev: največ 20 prijav na IP na uro
async function rateOk(env, ip) {
  const k = "rl:" + ip + ":" + Math.floor(Date.now() / 3600000);
  const n = parseInt((await cGet(k)) || "0", 10);
  if (n >= 20) return false;
  await cPut(k, String(n + 1), 3700);
  return true;
}

// ---------- začasni predpomnilnik (pomnilnik + Cache API) – NE porablja dnevnih zapisov KV ----------
// KV (REPORTS) je samo za trajne podatke; vse, kar lahko izgine in se samo znova naloži, gre sem.
const MEM = new Map();
const CKEY = k => "https://smer-cache.internal/" + encodeURIComponent(k);
async function cGet(k, type) {
  const now = Date.now(); let m = MEM.get(k);
  if (!m || m.exp <= now) { m = null; try { const r = await caches.default.match(CKEY(k)); if (r) { const exp = +r.headers.get("x-exp") || 0; if (exp > now) { m = { v: await r.text(), exp }; MEM.set(k, m); } } } catch (e) {} }
  if (!m) return null;
  if (type === "json") { try { return JSON.parse(m.v); } catch (e) { return null; } }
  return m.v;
}
async function cPut(k, v, ttl) {
  const s = typeof v === "string" ? v : JSON.stringify(v), exp = Date.now() + ttl * 1000;
  MEM.set(k, { v: s, exp }); if (MEM.size > 200) MEM.delete(MEM.keys().next().value);
  try { await caches.default.put(CKEY(k), new Response(s, { headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=" + Math.max(60, Math.ceil(ttl)), "x-exp": String(exp) } })); } catch (e) {}
}
async function cDel(k) { MEM.delete(k); try { await caches.default.delete(CKEY(k)); } catch (e) {} }
// cron poskusi (Overpass) le ob določeni minuti v vsakih "every" minutah – brez zapisovanja "meta.try" v KV
const slot = (now, every, off) => Math.floor(now / 60000) % every === off;

export default {
  async scheduled(event, env, ctx) { ctx.waitUntil(runPlans(env)); ctx.waitUntil(refreshOsmCams(env, false)); ctx.waitUntil(refreshCamRegions(env)); ctx.waitUntil(napProbe(env)); ctx.waitUntil(refreshOsmSchools(env)); ctx.waitUntil(refreshPoi(env, "spar")); ctx.waitUntil(refreshPoi(env, "casino")); },
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { headers: CORS });

    if (url.pathname === "/" || url.pathname === "/index.html")
      return page(env, "app:index");
    if (url.pathname === "/api") return json({ ok: true, app: "HymerNav", types: Object.keys(TYPES) });

    // ---- namestitev na začetni zaslon (ikone, manifest, service worker) ----
    if (url.pathname === "/manifest.json") return new Response(JSON.stringify(MANIFEST), { headers: { "Content-Type": "application/manifest+json", "Cache-Control": "max-age=3600" } });
    // ---- različica aplikacije (za gumb Osveži) ----
    if (url.pathname === "/version") {
      const html = (await env.REPORTS.get("app:index", { cacheTtl: 30 })) || "";
      const h = [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(html)))].slice(0, 6).map(b => b.toString(16).padStart(2, "0")).join("");
      return json({ v: h });
    }
    // ---- posrednik za prenos zemljevida OpenFreeMap (brez signala); doda ime aplikacije, kot zahteva OpenFreeMap ----
    if (url.pathname.startsWith("/ofm/")) {
      const t = "https://tiles.openfreemap.org/" + url.pathname.slice(5) + url.search;
      const r = await fetch(t, { headers: { "User-Agent": "HymerNav-navigacija/1.0 (osebna navigacija; prenos za vožnjo brez signala)" }, cf: { cacheTtl: 604800, cacheEverything: true } });
      return new Response(r.body, { status: r.status, headers: { "Content-Type": r.headers.get("Content-Type") || "application/octet-stream", "Access-Control-Allow-Origin": "*", "Cache-Control": "public, max-age=86400" } });
    }
    if (url.pathname === "/sw.js") return new Response(SW_JS, { headers: { "Content-Type": "application/javascript; charset=utf-8", "Cache-Control": "no-cache", "Service-Worker-Allowed": "/" } });
    const ic = url.pathname.match(/^\/icon-(180|192|512)\.png$/);
    if (ic) { const b = env.REPORTS && await env.REPORTS.get("icon:512", "arrayBuffer"); return b ? new Response(b, { headers: { "Content-Type": "image/png", "Cache-Control": "max-age=86400" } }) : new Response("", { status: 404 }); }

    if (!env.REPORTS) return json({ error: "Manjka KV vezava REPORTS" }, 500);

    // ---- pot za avtodom: HERE z merami vozila (višina, širina, dolžina, teža), vrnjeno v obliki OSRM ----
    if (url.pathname === "/camper") {
      if (!env.HERE_KEY) return json({ error: "HERE_KEY ni nastavljen" }, 501);
      let b = {};
      if (req.method === "POST") { try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); } }
      else { const g = k => url.searchParams.get(k); b = { pts: [g("from"), g("to")].filter(Boolean).map(s => s.split(",").map(Number)), veh: { h: +g("h") || 3, w: +g("w") || 2.3, l: +g("l") || 6.5, t: +g("t") || 3500 }, alts: g("alts") === "1" }; }
      const pts = (b.pts || []).filter(p => Array.isArray(p) && p.length === 2 && isFinite(p[0]) && isFinite(p[1])).slice(0, 12);
      if (pts.length < 2) return json({ error: "Premalo točk" }, 400);
      const v = b.veh || {}; const cm = x => Math.round(Math.max(1, Math.min(6, +x || 0)) * 100);
      const f = p => (+p[0]).toFixed(6) + "," + (+p[1]).toFixed(6);
      const q = new URLSearchParams({ transportMode: "car", origin: f(pts[0]), destination: f(pts[pts.length - 1]), return: "polyline,actions,instructions,summary", lang: "sl-SI",
        "vehicle[height]": String(cm(v.h || 3)), "vehicle[width]": String(cm(v.w || 2.3)), "vehicle[length]": String(Math.round(Math.max(2, Math.min(20, +v.l || 6.5)) * 100)),
        "vehicle[grossWeight]": String(Math.round(Math.max(1000, Math.min(12000, +v.t || 3500)))), apiKey: env.HERE_KEY });
      if (b.alts && pts.length === 2) q.set("alternatives", "2");
      if (b.avoidHwy) q.set("avoid[features]", "controlledAccessHighway");
      for (const p of pts.slice(1, -1)) q.append("via", f(p));
      try {
        const r = await fetch("https://router.hereapi.com/v8/routes?" + q.toString(), { signal: AbortSignal.timeout(20000) });
        const j = await r.json();
        if (!r.ok) return json({ error: "HERE " + r.status + ": " + (j.title || j.error_description || j.error || "") }, 502);
        const sev = { light: "slight ", heavy: "sharp " };
        const mod = a => a.direction === "middle" || !a.direction ? "straight" : (sev[a.severity] || "") + a.direction;
        const name = a => { const n = a.nextRoad || {}; return { name: ((n.name || [])[0] || {}).value || "", ref: ((n.number || [])[0] || {}).value || "" }; };
        const routes = (j.routes || []).map(rt => {
          let coords = [], dur = 0, dist = 0; const legs = []; const notices = [];
          (rt.sections || []).forEach((sec, si) => {
            const poly = decodeFlexPoly(sec.polyline); const base = coords.length ? coords.length - 1 : 0;
            if (coords.length) poly.shift(); for (const p of poly) coords.push([Math.round(p[1] * 1e6) / 1e6, Math.round(p[0] * 1e6) / 1e6]);
            const full = decodeFlexPoly(sec.polyline);
            dur += (sec.summary || {}).duration || 0; dist += (sec.summary || {}).length || 0;
            for (const n of sec.notices || []) notices.push({ code: n.code, title: n.title || "", sev: n.severity || "" });
            const steps = [];
            for (const a of sec.actions || []) {
              const p = full[Math.min(a.offset || 0, full.length - 1)] || full[0]; const loc = [p[1], p[0]]; const nm = name(a);
              let m = null;
              switch (a.action) {
                case "depart": m = { type: "depart" }; break;
                case "arrive": m = { type: "arrive" }; break;
                case "turn": case "uTurn": m = { type: "turn", modifier: a.action === "uTurn" ? "uturn" : mod(a) }; break;
                case "keep": m = { type: "fork", modifier: mod(a) }; break;
                case "continue": m = { type: "continue", modifier: "straight" }; break;
                case "roundaboutEnter": continue;
                case "roundaboutExit": m = { type: "roundabout", modifier: mod(a), exit: +a.exit || 0 }; break;
                case "ramp": m = { type: "on ramp", modifier: mod(a) }; break;
                case "exit": m = { type: "off ramp", modifier: mod(a) }; break;
                case "enterHighway": m = { type: "merge", modifier: mod(a) }; break;
                default: continue;
              }
              m.location = loc; steps.push({ maneuver: m, name: nm.name, ref: nm.ref, instruction: a.instruction || "" });
            }
            legs.push({ steps });
          });
          return { geometry: { type: "LineString", coordinates: coords }, duration: dur, distance: dist, legs, notices };
        });
        if (!routes.length) return json({ code: "NoRoute", routes: [] });
        return json({ code: "Ok", routes, src: "here-camper" });
      } catch (e) { return json({ error: "HERE ni dosegljiv: " + (e.name || e.message) }, 502); }
    }
    // ---- števec v avtodomu (Hymer): telefon pošlje pot, števec jo prebere ----
    if (url.pathname === "/cluster" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const t = Date.now();
      if (b.stop) { await env.REPORTS.put("cluster:route", JSON.stringify({ t, stop: true })); return json({ ok: true, t }); }
      if (!Array.isArray(b.coords) || b.coords.length < 2) return json({ error: "Manjka pot" }, 400);
      const o = { t, veh: b.veh && typeof b.veh === "object" ? b.veh : null, name: String(b.name || "").slice(0, 120), coords: b.coords.slice(0, 8000), cum: Array.isArray(b.cum) ? b.cum.slice(0, 8000) : [],
        steps: Array.isArray(b.steps) ? b.steps.slice(0, 800) : [], length: +b.length || 0, duration: +b.duration || 0 };
      await env.REPORTS.put("cluster:route", JSON.stringify(o));
      return json({ ok: true, t });
    }
    if (url.pathname === "/cluster/extra" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const raw = await env.REPORTS.get("cluster:route"); if (!raw) return json({ error: "Ni poti" }, 404);
      const o = JSON.parse(raw); if (o.stop || o.t !== +b.t) return json({ error: "Druga pot" }, 409);
      if (Array.isArray(b.lim)) o.lim = b.lim.slice(0, 4000);
      if (Array.isArray(b.cams)) o.cams = b.cams.slice(0, 800);
      if (b.veh && typeof b.veh === "object") o.veh = b.veh;
      o.u = Date.now(); await env.REPORTS.put("cluster:route", JSON.stringify(o));
      return json({ ok: true, u: o.u });
    }
    if (url.pathname === "/cluster" && req.method === "GET") {
      const raw = await env.REPORTS.get("cluster:route");
      if (!raw) return json({ t: 0 });
      const since = +url.searchParams.get("t") || 0;
      if (since) { const o = JSON.parse(raw); if ((o.u || o.t) === since) return json({ t: o.t, same: true }); }
      return new Response(raw, { headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...CORS } });
    }

    if (url.pathname === "/reports" && req.method === "GET") {
      const list = await load(env);
      return json(list.map(({ id, type, lat, lon, t, exp, score, heading }) => ({ id, type, lat, lon, t, exp, score, heading })));
    }

    if (url.pathname === "/reports" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const lat = +b.lat, lon = +b.lon;
      if (!TYPES[b.type]) return json({ error: "Neznana vrsta" }, 400);
      if (!(lat > 40 && lat < 50 && lon > 9 && lon < 22)) return json({ error: "Izven območja" }, 400);
      const ip = req.headers.get("CF-Connecting-IP") || "x";
      if (!(await rateOk(env, ip))) return json({ error: "Preveč prijav, poskusi kasneje" }, 429);
      const list = await load(env);
      // ista vrsta v 150 m -> potrdi obstoječo namesto nove
      const near = list.find(r => r.type === b.type && dist(r.lat, r.lon, lat, lon) < 150);
      if (near) {
        near.score = Math.min(near.score + 1, 10);
        near.exp = Math.max(near.exp, Date.now() + TYPES[b.type] * 60000);
        await save(env, list);
        return json({ ok: true, id: near.id, merged: true });
      }
      const r = {
        id: crypto.randomUUID().slice(0, 8), type: b.type,
        lat: Math.round(lat * 1e5) / 1e5, lon: Math.round(lon * 1e5) / 1e5,
        heading: Number.isFinite(+b.heading) ? Math.round(+b.heading) : null,
        t: Date.now(), exp: Date.now() + TYPES[b.type] * 60000, score: 1,
      };
      list.push(r); await save(env, list);
      return json({ ok: true, id: r.id });
    }

    // ---- posrednik za Overpass (omejitve, radarji, bencinske), s predpomnilnikom ----
    if (url.pathname === "/op" && req.method === "POST") {
      const body = await req.text();
      const key = new Request("https://op.cache/" + [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(body)))].map(b => b.toString(16).padStart(2, "0")).join(""));
      const cache = caches.default;
      const hit = await cache.match(key);
      if (hit) { const r = new Response(hit.body, hit); r.headers.set("X-Cache", "HIT"); for (const [k, v] of Object.entries(CORS)) r.headers.set(k, v); return r; }
      const errs = [];
      for (const u of ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]) {
        try {
          const r = await fetch(u, { method: "POST", body, headers: { "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "HymerNav-navigacija/1.0 (osebna raba)" }, signal: AbortSignal.timeout(25000) });
          if (!r.ok) { errs.push(u.split("/")[2] + " " + r.status); continue; }
          const t = await r.text();
          if (!t.startsWith("{")) { errs.push(u.split("/")[2] + " ni JSON"); continue; }
          const out = new Response(t, { headers: { "Content-Type": "application/json", "Cache-Control": "max-age=86400", ...CORS } });
          await cache.put(key, out.clone());
          return out;
        } catch (e) { errs.push(u.split("/")[2] + " " + (e.name || e.message)); }
      }
      return json({ error: "Overpass ni dosegljiv", errs }, 502);
    }
    // ---- HERE: omejitve hitrosti za pot (ključ je skrivnost HERE_KEY) ----
    if (url.pathname === "/here" && req.method === "POST") {
      if (!env.HERE_KEY) return json({ error: "HERE_KEY ni nastavljen" }, 501);
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const pts = (b.pts || []).filter(p => Array.isArray(p) && p.length === 2).slice(0, 27);
      if (pts.length < 2) return json({ error: "Premalo točk" }, 400);
      const f = p => (+p[0]).toFixed(5) + "," + (+p[1]).toFixed(5);
      const q = new URLSearchParams({ transportMode: "car", origin: f(pts[0]), destination: f(pts[pts.length - 1]), return: "polyline,tolls,summary", spans: "speedLimit", currency: "EUR", apiKey: env.HERE_KEY });
      for (const v of pts.slice(1, -1)) q.append("via", f(v) + "!passThrough=true");
      const key = new Request("https://here.cache/" + [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(q.toString())))].map(x => x.toString(16).padStart(2, "0")).join(""));
      const hit = await caches.default.match(key);
      if (hit) { const r = new Response(hit.body, hit); for (const [k, v] of Object.entries(CORS)) r.headers.set(k, v); return r; }
      try {
        const r = await fetch("https://router.hereapi.com/v8/routes?" + q.toString(), { signal: AbortSignal.timeout(20000) });
        const j = await r.json();
        if (!r.ok) return json({ error: "HERE " + r.status + ": " + (j.title || j.error_description || j.error || "") }, 502);
        const out = { sections: [], tolls: [], ferries: [] }; const agg = {};
        for (const sec of ((j.routes || [])[0] || {}).sections || []) {
          if (sec.transport && sec.transport.mode === "ferry") { const d = (sec.departure || {}).place || {}, a = (sec.arrival || {}).place || {};
            out.ferries.push({ from: d.name || "", to: a.name || "", dur: sec.summary ? sec.summary.duration : null, len: sec.summary ? sec.summary.length : null, dep: d.location ? [d.location.lat, d.location.lng] : null, arr: a.location ? [a.location.lat, a.location.lng] : null }); }
          // cestnine: za vsak cestninski odsek izberem ceno za gotovino/kartico; vinjeta (pass) šteje enkrat na državo
          for (const t of sec.tolls || []) { const cc = (t.countryCode || "").toUpperCase(); const fares = t.fares || []; if (!fares.length) continue;
            const f = fares.find(x => (x.paymentMethods || []).some(m => /cash|card/i.test(m))) || fares[0];
            const pr = f.convertedPrice || f.price || {}; const v = +pr.value; if (!(v >= 0)) continue;
            const g = agg[cc] || (agg[cc] = { cc, cost: 0, pass: 0, cur: pr.currency || "EUR", names: [] });
            if (f.pass) g.pass = Math.max(g.pass, v); else g.cost += v;
            const nm = t.tollSystem || (t.tollSystems && t.tollSystems[0] && t.tollSystems[0].name) || ""; if (nm && !g.names.includes(nm) && g.names.length < 3) g.names.push(nm); }
          const poly = decodeFlexPoly(sec.polyline).map(p => [Math.round(p[0] * 1e5) / 1e5, Math.round(p[1] * 1e5) / 1e5]);
          out.sections.push({ poly, spans: (sec.spans || []).map(sp => ({ o: sp.offset, v: sp.speedLimit != null ? Math.round(sp.speedLimit * 3.6 / 5) * 5 : null })) });
        }
        out.tolls = Object.values(agg).map(g => ({ ...g, cost: Math.round(g.cost * 100) / 100, pass: Math.round(g.pass * 100) / 100 }));
        const resp = new Response(JSON.stringify(out), { headers: { "Content-Type": "application/json", "Cache-Control": "max-age=86400", ...CORS } });
        await caches.default.put(key, resp.clone());
        return resp;
      } catch (e) { return json({ error: "HERE ni dosegljiv: " + (e.name || e.message) }, 502); }
    }
    // ---- posrednik za Valhallo (omejitve hitrosti za pot) ----
    if (url.pathname === "/vl" && req.method === "POST") {
      try {
        const r = await fetch("https://valhalla1.openstreetmap.de/trace_attributes", { method: "POST", body: await req.text(), headers: { "Content-Type": "application/json", "User-Agent": "HymerNav-navigacija/1.0 (osebna raba)" }, signal: AbortSignal.timeout(20000) });
        return new Response(await r.text(), { status: r.status, headers: { "Content-Type": "application/json", ...CORS } });
      } catch (e) { return json({ error: "Valhalla ni dosegljiva: " + (e.name || e.message) }, 502); }
    }
    // ---- seznami za servise: trgovine Spar in igralnice po Sloveniji (OSM, tedensko) ----
    if (url.pathname.startsWith("/poi/") && req.method === "GET") {
      const k = url.pathname.slice(5); if (!POI[k]) return json({ error: "neznano" }, 404);
      const d = (await env.REPORTS.get("poi:" + k, "json")) || { t: 0, list: [] };
      if (!d.list.length || url.searchParams.get("refresh") === "1") ctx.waitUntil(refreshPoi(env, k, url.searchParams.get("refresh") === "1"));
      return json(d);
    }
    // ---- šole in vrtci (OSM), osveženo enkrat na teden ----
    if (url.pathname === "/schools" && req.method === "GET") {
      const d = (await env.REPORTS.get("osm:schools", "json")) || { t: 0, list: [] };
      if (!d.list.length || url.searchParams.get("refresh") === "1") ctx.waitUntil(refreshOsmSchools(env, url.searchParams.get("refresh") === "1"));
      return json(d);
    }
    // ---- radarji za vso Slovenijo (strežnik jih osveži enkrat na dan) ----
    if (url.pathname === "/cams/osm" && req.method === "GET") {
      if (url.searchParams.get("refresh") === "1") ctx.waitUntil(refreshOsmCams(env, true));
      const d = (await env.REPORTS.get("cams:osm", "json")) || { t: 0, list: [] };
      // še sosednje države (vsaka regija posebej, osveženo enkrat na dan)
      const seen = new Set(d.list.map(c => c.lat.toFixed(4) + "," + c.lon.toFixed(4)));
      for (const k of Object.keys(CAM_REG)) { const r = await env.REPORTS.get("cams:reg:" + k, "json"); if (!r) continue;
        for (const c of r.list) { const key = c.lat.toFixed(4) + "," + c.lon.toFixed(4); if (!seen.has(key)) { seen.add(key); d.list.push(c); } } }
      return json(d);
    }
    // ---- dnevnik napak iz aplikacije (za iskanje napak) ----
    if (url.pathname === "/log" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { b = {}; }
      const list = (await env.REPORTS.get("log", "json")) || [];
      list.push({ t: Date.now(), m: String(b.m || "").slice(0, 400) });
      await env.REPORTS.put("log", JSON.stringify(list.slice(-80)), { expirationTtl: 7 * 86400 });
      return json({ ok: true });
    }

    // ---- stalni radarji, ki jih doda voznik (trajno) ----
    if (url.pathname === "/cams" && req.method === "GET") {
      return json((await env.REPORTS.get("cams:user", "json")) || []);
    }
    if (url.pathname === "/cams" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const lat = +b.lat, lon = +b.lon;
      if (!(lat > 40 && lat < 50 && lon > 9 && lon < 22)) return json({ error: "Izven območja" }, 400);
      const ip = req.headers.get("CF-Connecting-IP") || "x";
      if (!(await rateOk(env, ip))) return json({ error: "Preveč prijav, poskusi kasneje" }, 429);
      const list = (await env.REPORTS.get("cams:user", "json")) || [];
      const near = list.find(c => dist(c.lat, c.lon, lat, lon) < 80);
      if (near) return json({ ok: true, id: near.id, merged: true });
      const lim = parseInt(b.lim, 10);
      const c = { id: crypto.randomUUID().slice(0, 8), lat: Math.round(lat * 1e5) / 1e5, lon: Math.round(lon * 1e5) / 1e5,
        heading: Number.isFinite(+b.heading) ? Math.round(+b.heading) : null, lim: lim > 0 && lim < 200 ? lim : null, t: Date.now() };
      list.push(c); await env.REPORTS.put("cams:user", JSON.stringify(list.slice(-2000)));
      return json({ ok: true, id: c.id });
    }
    const cd = url.pathname.match(/^\/cams\/([\w-]+)\/delete$/);
    if (cd && req.method === "POST") {
      const list = (await env.REPORTS.get("cams:user", "json")) || [];
      await env.REPORTS.put("cams:user", JSON.stringify(list.filter(c => c.id !== cd[1])));
      return json({ ok: true });
    }

    const m = url.pathname.match(/^\/reports\/([\w-]+)\/vote$/);
    if (m && req.method === "POST") {
      let b; try { b = await req.json(); } catch { b = {}; }
      const list = await load(env);
      const r = list.find(x => x.id === m[1]);
      if (!r) return json({ ok: true, gone: true });
      if (+b.v > 0) { r.score = Math.min(r.score + 1, 10); r.exp = Math.max(r.exp, Date.now() + TYPES[r.type] * 30000); }
      else r.score -= 1;
      await save(env, list.filter(x => x.score > 0));
      return json({ ok: true, score: r.score });
    }

    // ---- cene goriva (goriva.si) ----
    if (url.pathname === "/border") return json(await borderDelays(env));
    if (url.pathname === "/nap/cams") return json(await napCached(env, "nap:camsv", 86400, parseCameras, "b2b.cameras.datexii33"));
    if (url.pathname === "/nap/wind") return json(await napCached(env, "nap:wind", 240, parseWind, "b2b.wind.datexii33"));
    if (url.pathname === "/nap/rest") return json(await napCached(env, "nap:rest", 86400, parseRest, "b2b.restareas.datexii33"));
    if (url.pathname === "/fuel/route" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const pts = (b.pts || []).filter(p => Array.isArray(p) && p.length === 2).slice(0, 18);
      const radius = Math.min(20000, Math.max(2000, +b.radius || 6000));
      const seen = new Map(); let fails = 0;
      await Promise.all(pts.map(async p => {
        const la = +p[0], lo = +p[1];
        // Slovenija (goriva.si) – razen globoko v tujini; Avstrija (uradni E-Control)
        if (la > 45.35 && la < 46.95 && lo > 13.3 && lo < 16.65) { try { for (const st of await gorivaNear(env, la, lo, radius)) seen.set(st.id, st); } catch (e) { fails++; } }
        if (la > 46.35 && la < 49.1 && lo > 9.5 && lo < 17.2) { try { for (const st of await econtrolNear(env, la, lo, radius)) seen.set(st.id, st); } catch (e) {} }
      }));
      if (!seen.size && fails) return json({ error: "goriva.si ni dosegljiv" }, 502);
      return json({ stations: [...seen.values()] });
    }
    if (url.pathname === "/fuel") return json(await fuelPrices(env, +url.searchParams.get("lat") || 45.55, +url.searchParams.get("lon") || 13.73));

    // ---- obvestila (web push) in opomniki ----
    // ---- števec: varovanje in posodobitve ----
    if (url.pathname === "/sentry" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { b = {}; }
      if (!(await ckOk(env, b.k))) return json({ error: "Napačen ključ" }, 403);
      const last = +(await env.REPORTS.get("sentry:last") || 0);
      if (Date.now() - last < 30000) return json({ ok: false, error: "Prepogosto" }, 429);
      await env.REPORTS.put("sentry:last", String(Date.now()), { expirationTtl: 3600 });
      const msg = String(b.msg || "zaznano gibanje").slice(0, 120);
      const list = await env.REPORTS.list({ prefix: "push:" });
      let sent = 0;
      for (const k of list.keys) { try { const st = await notify(env, k.name.slice(5), { title: "Hymer · varovanje", body: msg, tag: "sentry" }); if (st >= 200 && st < 300) sent++; } catch (e) {} }
      if (!list.keys.length) return json({ ok: false, error: "Na telefonu v HymerNavu vklopi obvestila" });
      return json({ ok: sent > 0, sent });
    }
    // --- števec: seznanitev s telefonom in ukazi (zaščiteno s ključem) ---
    if (url.pathname === "/cluster/pair/wait" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const code = String(b.code || ""); if (!/^\d{6}$/.test(code)) return json({ error: "Napačna koda" }, 400);
      const p = await env.REPORTS.get("pair:" + code, "json");
      if (p && p.key) { await env.REPORTS.delete("pair:" + code); return json({ key: p.key }); }
      if (!p) await env.REPORTS.put("pair:" + code, JSON.stringify({ t: Date.now() }), { expirationTtl: 900 });
      return json({ wait: true });
    }
    if (url.pathname === "/cluster/pair" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const fails = +(await env.REPORTS.get("pair:fails") || 0);
      if (fails >= 10) return json({ error: "Preveč poskusov, poskusi čez 10 minut" }, 429);
      const code = String(b.code || "").replace(/\D/g, "");
      const p = /^\d{6}$/.test(code) ? await env.REPORTS.get("pair:" + code, "json") : null;
      if (!p) { await env.REPORTS.put("pair:fails", String(fails + 1), { expirationTtl: 600 }); return json({ error: "Koda ne obstaja ali je potekla" }, 404); }
      let key = await env.REPORTS.get("cluster:key");
      if (!key) { const u = new Uint8Array(24); crypto.getRandomValues(u); key = [...u].map(x => x.toString(16).padStart(2, "0")).join(""); await env.REPORTS.put("cluster:key", key); }
      await env.REPORTS.put("pair:" + code, JSON.stringify({ t: p.t, key }), { expirationTtl: 900 });
      return json({ key });
    }
    if (url.pathname === "/cluster/rekey" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { b = {}; }
      if (!(await ckOk(env, b.k))) return json({ error: "Napačen ključ" }, 403);
      await env.REPORTS.delete("cluster:key"); return json({ ok: true });
    }
    if (url.pathname.startsWith("/cluster/cmd") || url.pathname.startsWith("/cluster/state")) {
      if (req.method !== "POST") return json({ error: "Napačen zahtevek" }, 405);
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      if (!(await ckOk(env, b.k))) return json({ error: "Napačen ključ" }, 403);
      if (url.pathname === "/cluster/cmd") {
        const ok = ["theme", "page", "sentry", "voice", "auto", "night", "boot", "sentrytest", "side", "radio", "service", "lang"];
        if (!ok.includes(b.cmd)) return json({ error: "Neznan ukaz" }, 400);
        const q = (await env.REPORTS.get("cluster:cmd", "json")) || { last: 0, list: [] };
        const n = (q.last || 0) + 1;
        q.list = [...(q.list || []), { n, t: Date.now(), cmd: b.cmd, arg: typeof b.arg === "string" ? b.arg.slice(0, 20) : !!b.arg }].slice(-12); q.last = n;
        await env.REPORTS.put("cluster:cmd", JSON.stringify(q));
        return json({ ok: true, n });
      }
      if (url.pathname === "/cluster/cmd/poll") {
        const after = +b.after || 0;
        const q = (await env.REPORTS.get("cluster:cmd", { type: "json", cacheTtl: 30 })) || { last: 0, list: [] };
        return json({ last: q.last || 0, list: (q.list || []).filter(c => c.n > after) });
      }
      if (url.pathname === "/cluster/state") {
        const o = { t: Date.now() }; for (const k of ["theme", "page", "sentry", "voice", "auto", "night", "ver", "speed", "demo", "moving", "lang"]) if (k in b) o[k] = typeof b[k] === "string" ? b[k].slice(0, 20) : b[k];
        for (const k of ["side", "radio"]) if (b[k] && typeof b[k] === "object") { const j = JSON.stringify(b[k]); if (j.length < 1500) o[k] = JSON.parse(j); }
        const prev = await env.REPORTS.get("cluster:state", "json"); const same = prev && ["theme", "page", "sentry", "voice", "auto", "night", "ver", "demo"].every(k => prev[k] === o[k]);
        await cPut("cluster:state", o, 900);
        if (!same || o.t - (prev.t || 0) > 30 * 60e3) await env.REPORTS.put("cluster:state", JSON.stringify(o));
        return json({ ok: true });
      }
      if (url.pathname === "/cluster/state/get") { const a = await cGet("cluster:state", "json"), b2 = await env.REPORTS.get("cluster:state", "json"); return json(a && (!b2 || a.t > b2.t) ? a : (b2 || {})); }
      return json({ error: "Ni najdeno" }, 404);
    }
    if (url.pathname === "/cluster/ver") return json({ ver: (await env.REPORTS.get("cluster:ver")) || "" });
    if (url.pathname === "/cluster/app" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      if (!(await ckOk(env, b.k))) return json({ error: "Napačen ključ" }, 403);
      const html = typeof b.html === "string" ? b.html : "";
      const m = html.match(/const APPV='([0-9.]+)'/);
      if (!m || html.length < 50000 || !/<html/i.test(html.slice(0, 3000))) return json({ error: "To ni datoteka števca" }, 400);
      const old = await env.REPORTS.get("cluster:app"); const oldV = await env.REPORTS.get("cluster:ver");
      if (old) { await env.REPORTS.put("cluster:app:prev", old); await env.REPORTS.put("cluster:ver:prev", oldV || ""); }
      await env.REPORTS.put("cluster:app", html); await env.REPORTS.put("cluster:ver", m[1]);
      return json({ ok: true, ver: m[1], prev: oldV || "" });
    }
    if (url.pathname === "/cluster/rollback" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { b = {}; }
      if (!(await ckOk(env, b.k))) return json({ error: "Napačen ključ" }, 403);
      const p = await env.REPORTS.get("cluster:app:prev"); const pv = await env.REPORTS.get("cluster:ver:prev");
      if (!p) return json({ error: "Ni prejšnje različice" }, 404);
      await env.REPORTS.put("cluster:app", p); await env.REPORTS.put("cluster:ver", pv || "0"); await env.REPORTS.delete("cluster:app:prev");
      return json({ ok: true, ver: pv });
    }
    if (url.pathname === "/cluster/app") {
      const h = await env.REPORTS.get("cluster:app");
      if (!h) return new Response("ni naložene različice", { status: 404, headers: { "Access-Control-Allow-Origin": "*" } });
      return new Response(h, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*", "X-Cluster-Ver": (await env.REPORTS.get("cluster:ver")) || "" } });
    }
    // --- samostojna aplikacija števca (stevec_app.py na Pi-ju): različica, nalaganje, prenos ---
    if (url.pathname === "/cluster/appver") return json({ ver: (await env.REPORTS.get("cluster:pyver")) || "" });
    if (url.pathname === "/cluster/apppy" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      if (!(await ckOk(env, b.k))) return json({ error: "Napačen ključ" }, 403);
      const py = typeof b.py === "string" ? b.py : "";
      const m = py.match(/^APPV = "(A[0-9.]+)"/m);
      if (!m || py.length < 20000 || py.length > 2000000 || !/def tek_zaslon\(/.test(py)) return json({ error: "To ni datoteka aplikacije števca" }, 400);
      const old = await env.REPORTS.get("cluster:py"); const oldV = await env.REPORTS.get("cluster:pyver");
      if (old) { await env.REPORTS.put("cluster:py:prev", old); await env.REPORTS.put("cluster:pyver:prev", oldV || ""); }
      await env.REPORTS.put("cluster:py", py); await env.REPORTS.put("cluster:pyver", m[1]);
      return json({ ok: true, ver: m[1], prev: oldV || "" });
    }
    if (url.pathname === "/cluster/apppy") {
      const h = await env.REPORTS.get("cluster:py");
      if (!h) return new Response("ni naložene različice", { status: 404, headers: { "Access-Control-Allow-Origin": "*" } });
      return new Response(h, { headers: { "Content-Type": "text/x-python; charset=utf-8", "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*", "X-Cluster-Ver": (await env.REPORTS.get("cluster:pyver")) || "" } });
    }
    if (url.pathname === "/push/key") return json({ key: await env.REPORTS.get("vapid:pub") });
    if (url.pathname === "/push/sub" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const s = b.sub || {};
      if (!s.endpoint || !/^https:\/\//.test(s.endpoint) || !s.keys || !s.keys.p256dh || !s.keys.auth) return json({ error: "Napačna naročnina" }, 400);
      const id = await sid(s.endpoint);
      await env.REPORTS.put("push:" + id, JSON.stringify({ endpoint: s.endpoint, keys: { p256dh: s.keys.p256dh, auth: s.keys.auth } }));
      return json({ ok: true, id });
    }
    if (url.pathname === "/push/test" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { b = {}; }
      const st = await notify(env, String(b.pushId || ""), { title: "HymerNav", body: "Obvestila delujejo.", tag: "test" });
      return json({ ok: st >= 200 && st < 300, status: st });
    }
    if (url.pathname === "/plans" && req.method === "GET") {
      const pid = url.searchParams.get("pushId") || "";
      const plans = (await env.REPORTS.get("plans", "json")) || [];
      return json(plans.filter(p => p.pushId === pid));
    }
    if (url.pathname === "/plans" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      if (!b.pushId || !(await env.REPORTS.get("push:" + b.pushId))) return json({ error: "Obvestila niso vklopljena" }, 400);
      const p = { id: crypto.randomUUID().slice(0, 8), pushId: String(b.pushId), type: b.type === "park" ? "park" : b.type === "commute" ? "commute" : "leave", name: String(b.name || "").slice(0, 60), t: Date.now() };
      if (p.type === "commute") {
        p.kind = b.kind === "home" ? "home" : "work"; p.hh = Math.max(0, Math.min(23, +b.hh | 0)); p.mm = Math.max(0, Math.min(59, +b.mm | 0));
        p.days = Array.isArray(b.days) ? b.days.map(Number).filter(d => d >= 1 && d <= 7) : [1, 2, 3, 4, 5];
        p.route = Array.isArray(b.route) ? b.route.slice(0, 160).filter(q => Array.isArray(q) && q.length === 2).map(q => [+(+q[0]).toFixed(5), +(+q[1]).toFixed(5)]) : [];
        if (p.route.length < 2) return json({ error: "Manjka pot" }, 400);
      } else if (p.type === "leave") {
        const num = v => Number.isFinite(+v) ? +v : null;
        p.arriveBy = num(b.arriveBy); p.dur = num(b.dur); p.factor = num(b.factor) || 1.1; p.buffer = num(b.buffer) ?? 300000;
        p.from = Array.isArray(b.from) ? b.from.map(Number) : null; p.to = Array.isArray(b.to) ? b.to.map(Number) : null;
        if (!p.arriveBy || !p.dur || !p.to) return json({ error: "Manjkajo podatki" }, 400);
        p.leaveAt = p.arriveBy - Math.round(p.dur * 1000 * p.factor) - p.buffer;
      } else {
        p.until = +b.until; if (!(p.until > Date.now())) return json({ error: "Napačen čas" }, 400);
      }
      let plans = (await env.REPORTS.get("plans", "json")) || [];
      if (p.type === "park") plans = plans.filter(x => !(x.type === "park" && x.pushId === p.pushId));
      if (p.type === "commute") plans = plans.filter(x => !(x.type === "commute" && x.pushId === p.pushId && x.kind === p.kind));
      plans.push(p); await env.REPORTS.put("plans", JSON.stringify(plans.slice(-50)));
      return json({ ok: true, plan: p });
    }
    const pd = url.pathname.match(/^\/plans\/([\w-]+)\/delete$/);
    if (pd && req.method === "POST") {
      let b; try { b = await req.json(); } catch { b = {}; }
      const plans = (await env.REPORTS.get("plans", "json")) || [];
      await env.REPORTS.put("plans", JSON.stringify(plans.filter(p => !(p.id === pd[1] && p.pushId === b.pushId))));
      return json({ ok: true });
    }

    // ---- DARS / NAP prometni dogodki ----
    if (url.pathname === "/dars") return json(await darsEvents(env, false));
    if (url.pathname === "/dars/raw") return json(await darsEvents(env, true));

    // ---- deli prihod ----
    const sv = url.pathname.match(/^\/s\/([\w-]+)$/);
    if (sv) return page(env, "app:share");

    if (url.pathname === "/share" && req.method === "POST") {
      let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
      const ip = req.headers.get("CF-Connecting-IP") || "x";
      if (!(await rateOk(env, "s" + ip))) return json({ error: "Preveč zahtevkov" }, 429);
      const id = crypto.randomUUID().replace(/-/g, "").slice(0, 10);
      const token = crypto.randomUUID().replace(/-/g, "");
      const s = { ...pickShare(b), name: String(b.name || "").slice(0, 30), token, t: Date.now(), u: Date.now() };
      await env.REPORTS.put("s:" + id, JSON.stringify(s), { expirationTtl: 4 * 3600 });
      return json({ ok: true, id, token });
    }
    const su = url.pathname.match(/^\/share\/([\w-]+)$/);
    if (su) {
      const k = "s:" + su[1];
      const s0 = await env.REPORTS.get(k, "json"); const sl = s0 && await cGet(k, "json"); const s = sl && sl.token === s0.token && (sl.u || 0) > (s0.u || 0) ? sl : s0;
      if (!s) return json({ error: "Ni najdeno" }, 404);
      if (req.method === "GET") { const { token, ...pub } = s; return json(pub); }
      if (req.method === "POST") {
        let b; try { b = await req.json(); } catch { return json({ error: "Napačen zahtevek" }, 400); }
        if (b.token !== s.token) return json({ error: "Ni dovoljeno" }, 403);
        Object.assign(s, pickShare(b), { u: Date.now() });
        if (b.done) { s.done = true; s.arrived = !!b.arrived; }
        await cPut(k, s, b.done ? 1800 : 4 * 3600);
        // v KV največ vsaki 2 min (gledalec v drugem podatkovnem središču vidi lego, staro največ 2 min); konec deljenja takoj
        if (b.done || !s0.kvU || s.u - s0.kvU >= 120000) { s.kvU = s.u; await env.REPORTS.put(k, JSON.stringify(s), { expirationTtl: b.done ? 1800 : 4 * 3600 }); await cPut(k, s, b.done ? 1800 : 4 * 3600); }
        return json({ ok: true });
      }
    }

    return json({ error: "Ni najdeno" }, 404);
  },
};

// ================= NAP (DARS) =================
// Skrivnosti v Cloudflare: NAP_USER (e-pošta) in NAP_PASS (geslo).
const NAP = "https://b2b.nap.si";
const NAP_FEEDS_DEFAULT = "b2b.events.geojson.sl_SI,b2b.roadworks.geojson.sl_SI,b2b.borderdelays.geojson"; // lahko prepišeš s spremenljivko NAP_FEEDS
async function napToken(env) {
  const cached = await cGet("nap:token", "json");
  if (cached && cached.exp > Date.now() + 60000) return cached.t;
  const r = await fetch(NAP + "/uc/user/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: "grant_type=password&username=" + encodeURIComponent(env.NAP_USER) + "&password=" + encodeURIComponent(env.NAP_PASS),
  });
  if (!r.ok) throw new Error("NAP prijava ni uspela (" + r.status + ")");
  const j = await r.json();
  const ttl = Math.max(300, (j.expires_in || 3600) - 120);
  await cPut("nap:token", { t: j.access_token, exp: Date.now() + ttl * 1000 }, ttl);
  return j.access_token;
}
async function darsEvents(env, raw) {
  if (!env.NAP_USER || !env.NAP_PASS) return { configured: false, events: [] };
  if (!raw) { const c = await cGet("nap:events", "json"); if (c) return c; }
  try {
    let token = await napToken(env);
    const out = { configured: true, t: Date.now(), events: [], feeds: {} };
    const feeds = String(env.NAP_FEEDS || NAP_FEEDS_DEFAULT).split(",").map(s => s.trim()).filter(Boolean);
    for (const feed of feeds) {
      let r = await fetch(NAP + "/data/" + feed, { headers: { Authorization: "bearer " + token } });
      if (r.status === 401) { await cDel("nap:token"); token = await napToken(env); r = await fetch(NAP + "/data/" + feed, { headers: { Authorization: "bearer " + token } }); }
      const text = await r.text();
      if (raw) { out.feeds[feed] = { status: r.status, type: r.headers.get("content-type"), sample: text.slice(0, 4000) }; continue; }
      if (!r.ok) { out.feeds[feed] = { status: r.status }; continue; }
      const ev = parseNap(text, feed);
      out.feeds[feed] = { status: r.status, n: ev.length };
      out.events.push(...ev);
    }
    if (!raw) await cPut("nap:events", out, 300);
    return out;
  } catch (e) { return { configured: true, error: String(e.message || e), events: [] }; }
}
function parseNap(text, feed) {
  let data; try { data = JSON.parse(text); } catch { return parseDatex(text, feed); }
  const arr = Array.isArray(data) ? data : data.features || data.events || data.data || data.items || (data.Contents && data.Contents[0] && data.Contents[0].Data && data.Contents[0].Data.Items) || [];
  return arr.map(x => {
    const p = x.properties || x;
    let lat = +(p.y_wgs ?? p.lat ?? p.latitude ?? p.Y), lon = +(p.x_wgs ?? p.lon ?? p.lng ?? p.longitude ?? p.X);
    const g = x.geometry;
    if (!(lat && lon) && g && g.coordinates) {
      let c = g.coordinates; while (Array.isArray(c[0])) c = c[0];
      lon = +c[0]; lat = +c[1];
    }
    const txt = [p.opis || p.Description || p.description || p.naslov || p.title || "", p.dodatnoPojasnilo || ""].filter(Boolean).join(" ");
    const cat = String(feed.includes("border") ? "Čakanje na meji" : p.vzrok || p.category || p.Category || p.type || (feed.includes("roadworks") ? "Delo na cesti" : "Dogodek"));
    return { id: String(p.id || p.EntityId || p.BorderCrossingId || p.Id || lat + "," + lon), lat, lon, cat, road: p.cesta || p.Road || p.road || "", text: String(txt).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().slice(0, 300), until: p.veljavnostDo || p.validTo || p.ValidTo || null, feed };
  }).filter(e => e.lat > 40 && e.lat < 50 && e.lon > 9 && e.lon < 22);
}
function parseDatex(xml, feed) {
  // preprosto branje DATEX II: vsak situationRecord z lokacijo in opisom
  const out = [];
  const recs = xml.split(/<(?:\w+:)?situationRecord[\s>]/).slice(1);
  for (const r of recs) {
    const lat = +(r.match(/<(?:\w+:)?latitude>([\d.]+)</) || [])[1], lon = +(r.match(/<(?:\w+:)?longitude>([\d.]+)</) || [])[1];
    if (!(lat && lon)) continue;
    const typ = (r.match(/xsi:type="(?:\w+:)?(\w+)"/) || [])[1] || (feed.includes("roadworks") ? "delo na cesti" : "dogodek");
    const vals = [...r.matchAll(/<(?:\w+:)?value[^>]*lang="sl"[^>]*>([^<]+)</g)].map(m => m[1]);
    const anyVal = vals.length ? vals : [...r.matchAll(/<(?:\w+:)?value[^>]*>([^<]+)</g)].map(m => m[1]);
    const id = (r.match(/id="([^"]+)"/) || [])[1] || lat + "," + lon;
    out.push({ id, lat, lon, cat: typ, road: "", text: anyVal.join(" ").slice(0, 300), until: (r.match(/<(?:\w+:)?overallEndTime>([^<]+)</) || [])[1] || null, feed });
  }
  return out;
}

// Strani aplikacije so shranjene v KV (ključa app:index in app:share), da jih lahko posodabljamo brez nove objave kode.
async function page(env, key) {
  const html = env.REPORTS && await env.REPORTS.get(key, { cacheTtl: 30 });
  if (!html) return new Response("Aplikacija se nalaga, poskusi čez minuto.", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  return new Response(html, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-cache" } });
}

// ================= opomniki (cron vsako minuto) =================
const hm = ts => new Intl.DateTimeFormat("sl-SI", { timeZone: "Europe/Ljubljana", hour: "numeric", minute: "2-digit" }).format(new Date(ts));
async function osrmDur(from, to) {
  const r = await fetch(`https://router.project-osrm.org/route/v1/driving/${from[1]},${from[0]};${to[1]},${to[0]}?overview=false`);
  if (!r.ok) return null; const j = await r.json(); return j.routes && j.routes[0] ? j.routes[0].duration : null;
}
async function runPlans(env) {
  const plans = (await env.REPORTS.get("plans", "json")) || [];
  if (!plans.length) return;
  const now = Date.now(); let changed = false;
  for (const p of plans) {
    if (p.type === "leave") {
      if (!p.rechecked && p.from && now >= p.leaveAt - 40 * 60000) {
        try { const d = await osrmDur(p.from, p.to); if (d) { p.dur = d; p.leaveAt = p.arriveBy - Math.round(d * 1000 * (p.factor || 1.1)) - (p.buffer ?? 300000); } } catch {}
        p.rechecked = true; changed = true;
      }
      if (!p.n1 && now >= p.leaveAt - 11 * 60000 && now < p.leaveAt - 60000) {
        await notify(env, p.pushId, { title: "Čez 10 minut odidi", body: `Proti ${p.name}: odhod ob ${hm(p.leaveAt)}, da boš tam do ${hm(p.arriveBy)}.`, tag: "leave-" + p.id });
        p.n1 = true; changed = true;
      }
      if (!p.n2 && now >= p.leaveAt - 60000) {
        await notify(env, p.pushId, { title: "Čas je za odhod", body: `Proti ${p.name} – vožnja približno ${Math.round(p.dur / 60)} min. Prihod do ${hm(p.arriveBy)}.`, tag: "leave-" + p.id });
        p.n1 = p.n2 = true; changed = true;
      }
      if (now > p.arriveBy + 30 * 60000) { p.dead = true; changed = true; }
    } else if (p.type === "commute") {
      const lt = ljTime(now);
      if (p.days.includes(lt.dow) && lt.hh === p.hh && Math.abs(lt.mm - p.mm) <= 1 && p.day !== lt.date) {
        p.day = lt.date; changed = true;
        try {
          const ev = await darsEvents(env, false); const hits = []; let delay = 0;
          for (const e of ev.events || []) {
            if (!e.lat) continue; let dm = 1e9; for (const q of p.route) { const d = dist(e.lat, e.lon, q[0], q[1]); if (d < dm) dm = d; }
            if (dm > 350) continue; const t = ((e.cat || "") + " " + (e.text || "")).toLowerCase();
            if (!/zastoj|kolon|zapor|nesreč|oviran|gost promet/.test(t)) continue;
            const m = t.match(/zamud\w*:?\s*(?:(\d+)\s*h\D*)?(\d+)\s*min/); const dl = m ? (+m[1] || 0) * 60 + +m[2] : 0; delay += dl;
            hits.push((e.road ? e.road.split(",")[0] + ": " : "") + (e.cat || "dogodek") + (dl ? " (+" + dl + " min)" : ""));
          }
          if (hits.length) await notify(env, p.pushId, { title: (p.kind === "work" ? "Na poti v službo" : "Na poti domov") + (delay ? ": +" + delay + " min" : ": pozor"), body: hits.slice(0, 3).join(" · ") + (delay >= 5 ? " Odidi malo prej." : ""), tag: "commute-" + p.kind });
        } catch (e) {}
      }
    } else if (p.type === "park") {
      if (!p.n1 && now >= p.until - 11 * 60000 && now < p.until - 60000) {
        await notify(env, p.pushId, { title: "Parkirnina poteče čez 10 minut", body: `Plačano do ${hm(p.until)}.`, tag: "park" });
        p.n1 = true; changed = true;
      }
      if (!p.n2 && now >= p.until - 60000) {
        await notify(env, p.pushId, { title: "Parkirnina je potekla", body: `Plačano je bilo do ${hm(p.until)}.`, tag: "park" });
        p.n1 = p.n2 = true; changed = true;
      }
      if (now > p.until + 60 * 60000) { p.dead = true; changed = true; }
    }
  }
  if (changed) await env.REPORTS.put("plans", JSON.stringify(plans.filter(p => !p.dead)));
}

// ================= web push (VAPID + aes128gcm, RFC 8291/8292) =================
const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64u = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4)), c => c.charCodeAt(0));
const cat = (...a) => { const n = a.reduce((s, x) => s + x.length, 0), o = new Uint8Array(n); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };
const te = s => new TextEncoder().encode(s);
async function sid(s) { return b64u(await crypto.subtle.digest("SHA-256", te(s))).slice(0, 20); }
async function hkdf(salt, ikm, info, len) {
  const k = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, k, len * 8));
}
async function encryptPush(sub, payload) {
  const ua = unb64u(sub.keys.p256dh), auth = unb64u(sub.keys.auth);
  const as = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const asPub = new Uint8Array(await crypto.subtle.exportKey("raw", as.publicKey));
  const uaKey = await crypto.subtle.importKey("raw", ua, { name: "ECDH", namedCurve: "P-256" }, false, []);
  const secret = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: uaKey }, as.privateKey, 256));
  const ikm = await hkdf(auth, secret, cat(te("WebPush: info\0"), ua, asPub), 32);
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, te("Content-Encoding: aes128gcm\0"), 16);
  const nonce = await hkdf(salt, ikm, te("Content-Encoding: nonce\0"), 12);
  const key = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, key, cat(te(payload), new Uint8Array([2]))));
  const rs = new Uint8Array([0, 0, 16, 0]);
  return cat(salt, rs, new Uint8Array([asPub.length]), asPub, ct);
}
async function vapidAuth(env, endpoint) {
  const jwk = JSON.parse(env.VAPID_JWK);
  const pub = await env.REPORTS.get("vapid:pub");
  const h = b64u(te(JSON.stringify({ typ: "JWT", alg: "ES256" })));
  const p = b64u(te(JSON.stringify({ aud: new URL(endpoint).origin, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: env.VAPID_SUB || "mailto:smer@example.com" })));
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, te(h + "." + p));
  return `vapid t=${h}.${p}.${b64u(sig)}, k=${pub}`;
}
async function notify(env, pushId, msg) {
  if (!env.VAPID_JWK) return 0;
  const sub = pushId && await env.REPORTS.get("push:" + pushId, "json");
  if (!sub) return 0;
  try {
    const body = await encryptPush(sub, JSON.stringify(msg));
    const r = await fetch(sub.endpoint, { method: "POST", headers: { TTL: "3600", Urgency: "high", "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", Authorization: await vapidAuth(env, sub.endpoint) }, body });
    if (r.status === 404 || r.status === 410) await env.REPORTS.delete("push:" + pushId);
    return r.status;
  } catch (e) { return -1; }
}

// ================= cene goriva =================
async function fuelPrices(env, lat, lon) {
  const ck = "fuel:" + lat.toFixed(1) + "," + lon.toFixed(1);
  const c = await cGet(ck, "json"); if (c) return c;
  const out = { ok: false, t: Date.now(), stations: [] };
  try {
    const r = await fetch(`https://goriva.si/api/v1/search/?position=${lat},${lon}&radius=20000`, { headers: { Accept: "application/json" } });
    const j = await r.json();
    const list = Array.isArray(j) ? j : j.results || [];
    const pick = (pr, re, no) => { for (const k of Object.keys(pr || {})) if (re.test(k) && !(no && no.test(k)) && +pr[k] > 0.5 && +pr[k] < 4) return +pr[k]; return null; };
    for (const s of list) {
      const pr = s.prices || {};
      const st = { name: s.name || s.franchise_name || "", lat: +(s.lat ?? s.latitude), lon: +(s.lng ?? s.lon ?? s.longitude), p95: pick(pr, /95/, /98|100|plus/i), pD: pick(pr, /dizel|diesel/i, /premium|plus|hvo/i) };
      if (st.lat && st.lon) out.stations.push(st);
    }
    const med = a => { a = a.filter(Boolean).sort((x, y) => x - y); return a.length ? a[Math.floor(a.length / 2)] : null; };
    out.p95 = med(out.stations.map(s => s.p95)); out.pD = med(out.stations.map(s => s.pD));
    out.ok = !!(out.p95 || out.pD);
  } catch (e) { out.error = String(e.message || e); }
  await cPut(ck, out, out.ok ? 3 * 3600 : 900);
  return out;
}

// vse črpalke okoli točke z goriva.si (s cenami), predpomnjeno 6 ur
// Avstrija: uradne cene E-Control (Spritpreisrechner), najbližje črpalke za dizel in bencin
async function econtrolNear(env, lat, lon, radius) {
  const ck = "fuelat:" + lat.toFixed(2) + "," + lon.toFixed(2);
  let c = await cGet(ck, "json");
  if (!c) {
    const get = async t => { const r = await fetch(`https://api.e-control.at/sprit/1.0/search/gas-stations/by-address?latitude=${lat}&longitude=${lon}&fuelType=${t}&includeClosed=false`, { headers: { Accept: "application/json" }, signal: AbortSignal.timeout(10000) }); if (!r.ok) throw new Error("e-control " + r.status); return r.json(); };
    const [d, b] = await Promise.all([get("DIE"), get("SUP").catch(() => [])]);
    const m = new Map();
    const add = (list, key) => { for (const s of list || []) { const L = s.location || {}; const la = +L.latitude, lo = +L.longitude; if (!la || !lo) continue; const id = "at" + s.id;
      const o = m.get(id) || { id, name: s.name || "Tankstelle", brand: "", lat: la, lon: lo, addr: [L.address, [L.postalCode, L.city].filter(Boolean).join(" ")].filter(Boolean).join(", "), open: s.open ? "odprto" : "", pD: null, p95: null, cc: "at" };
      const p = (s.prices || []).find(x => x && x.amount > 0.5 && x.amount < 4); if (p) o[key] = +p.amount; m.set(id, o); } };
    add(d, "pD"); add(b, "p95"); c = [...m.values()];
    await cPut(ck, c, 1800);
  }
  return c.filter(s => dist(lat, lon, s.lat, s.lon) <= radius);
}
async function gorivaNear(env, lat, lon, radius) {
  const ck = "fuelnear:" + lat.toFixed(2) + "," + lon.toFixed(2) + ":" + Math.round(radius / 1000);
  const c = await cGet(ck, "json"); if (c) return c;
  const pick = (pr, re, no) => { for (const k of Object.keys(pr || {})) if (re.test(k) && !(no && no.test(k)) && +pr[k] > 0.5 && +pr[k] < 4) return +pr[k]; return null; };
  let url = `https://goriva.si/api/v1/search/?position=${lat},${lon}&radius=${radius}`, out = [], pages = 0;
  while (url && pages < 6) {
    const r = await fetch(url, { headers: { Accept: "application/json" }, signal: AbortSignal.timeout(12000) });
    if (!r.ok) throw new Error("goriva " + r.status);
    const j = await r.json(); pages++;
    const list = Array.isArray(j) ? j : j.results || [];
    for (const s of list) {
      const la = +(s.lat ?? s.latitude), lo = +(s.lng ?? s.lon ?? s.longitude); if (!la || !lo) continue;
      const pr = s.prices || {};
      out.push({ id: s.pk ?? s.id ?? (la.toFixed(5) + "," + lo.toFixed(5)), name: s.name || s.franchise_name || "Bencinska", brand: s.franchise_name || "", lat: la, lon: lo,
        addr: s.address || "", open: s.open_hours || s.opening_hours || "", pD: pick(pr, /dizel|diesel/i, /premium|plus|hvo/i), p95: pick(pr, /95/, /98|100|plus/i) });
    }
    url = Array.isArray(j) ? null : j.next || null;
  }
  await cPut(ck, out, 6 * 3600);
  return out;
}

const MANIFEST = { name: "HymerNav", short_name: "HymerNav", start_url: "/", scope: "/", display: "standalone", orientation: "portrait", background_color: "#0f1720", theme_color: "#0f1720",
  icons: [{ src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" }] };
const SW_JS = `self.addEventListener("install",e=>self.skipWaiting());
self.addEventListener("activate",e=>e.waitUntil(self.clients.claim()));
// --- brez signala: aplikacija, knjižnice in zemljevid iz predpomnilnika ---
const OFF="smer-offline-v1",RT="smer-tiles-v1",APP="smer-app-v1";let rtPuts=0;
function tFetch(r,ms){return Promise.race([fetch(r),new Promise((_,rej)=>setTimeout(()=>rej(new Error("timeout")),ms))])}
async function netFirst(r,c,ms){try{const res=await tFetch(r,ms||8000);if(res&&res.ok){const cc=await caches.open(c);cc.put(r,res.clone()).catch(()=>{})}return res}
  catch(e){const m=await caches.match(r);if(m)return m;throw e}}
async function cacheFirst(r,c){const m=await caches.match(r);if(m)return m;const res=await fetch(r);if(res&&res.ok){const cc=await caches.open(c);cc.put(r,res.clone()).catch(()=>{})}return res}
async function rtPut(key,res,cap){const c=await caches.open(RT);await c.put(key,res);if(++rtPuts%50===0){const k=await c.keys();for(let i=0;i<k.length-cap;i++)await c.delete(k[i])}}
async function ofmTile(r,key){const o=await caches.open(OFF);const hit=await o.match(key);if(hit)return hit;
  try{const res=await tFetch(r,10000);if(res&&res.ok){rtPut(key,res.clone(),3000).catch(()=>{});return res}return res}
  catch(e){const c=await caches.open(RT);const m=await c.match(key);if(m)return m;return new Response(null,{status:204})}}
async function rasterTile(r){try{const res=await tFetch(r,6000);if(res&&(res.ok||res.type==="opaque"))rtPut(r,res.clone(),600).catch(()=>{});return res}
  catch(e){const m=await caches.match(r);if(m)return m;throw e}}
self.addEventListener("fetch",e=>{const r=e.request;if(r.method!=="GET")return;let u;try{u=new URL(r.url)}catch(_){return}
  if(r.mode==="navigate"&&u.origin===self.location.origin){e.respondWith(netFirst(r,APP,6000));return}
  if(u.host==="unpkg.com"){e.respondWith(cacheFirst(r,APP));return}
  if(u.host==="tiles.openfreemap.org"){const m=u.pathname.match(/\\/(\\d+)\\/(\\d+)\\/(\\d+)\\.pbf$/);
    if(m&&!/fonts/.test(u.pathname)){e.respondWith(ofmTile(r,"https://ofm.local/tile/"+m[1]+"/"+m[2]+"/"+m[3]));return}
    e.respondWith(netFirst(r,OFF,8000));return}
  if(/(^|\\.)arcgisonline\\.com$/.test(u.host)||u.host==="tile.openstreetmap.org"){e.respondWith(rasterTile(r));return}
});

self.addEventListener("push",e=>{let m={};try{m=e.data?e.data.json():{}}catch(_){m={body:e.data?e.data.text():""}}
  e.waitUntil(self.registration.showNotification(m.title||"HymerNav",{body:m.body||"",tag:m.tag||"smer",renotify:true,icon:"/icon-192.png",badge:"/icon-192.png",data:{url:m.url||"/"}}))});
self.addEventListener("notificationclick",e=>{e.notification.close();e.waitUntil(self.clients.matchAll({type:"window",includeUncontrolled:true}).then(l=>{for(const c of l){if("focus" in c)return c.focus()}return self.clients.openWindow((e.notification.data&&e.notification.data.url)||"/")}))});`;

function pickShare(b) {
  const o = {};
  for (const k of ["lat", "lon", "heading", "speed", "eta", "remain", "destLat", "destLon"]) if (Number.isFinite(+b[k]) && b[k] !== null && b[k] !== "") o[k] = +b[k];
  if (typeof b.dest === "string") o.dest = b.dest.slice(0, 60);
  if (Array.isArray(b.route)) o.route = b.route.slice(0, 400).filter(p => Array.isArray(p) && p.length === 2).map(p => [+p[0], +p[1]]);
  return o;
}

function dist(a1, o1, a2, o2) {
  const R = 6371000, r = x => x * Math.PI / 180;
  const s = Math.sin(r(a2 - a1) / 2) ** 2 + Math.cos(r(a1)) * Math.cos(r(a2)) * Math.sin(r(o2 - o1) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(s));
}



// ---------- stalni radarji iz OpenStreetMap za Slovenijo + obmejni pas ----------
// radarji za sosednje države: ena regija na zagon, vsaka enkrat na dan
const CAM_REG = { hr: "42.3,13.4,46.6,19.7", rs: "40.8,18.8,46.2,23.1", at: "46.3,9.5,49.1,17.2", hu: "45.7,16.1,48.6,22.9", it: "43.8,6.6,47.1,13.9" };
async function refreshCamRegions(env) {
  const now = Date.now();
  for (const [k, bb] of Object.entries(CAM_REG)) {
    const mk = "cams:reg:" + k + ":meta"; const cur = await env.REPORTS.get("cams:reg:" + k, "json");
    if (cur && now - cur.t < 24 * 3600e3) continue;
    if (!slot(now, 30, 7)) return; // poskus vsakih 30 min, brez zapisa v KV
    const q = `[out:json][timeout:90];(node[highway=speed_camera](${bb});node[enforcement~"maxspeed|average_speed"](${bb});)->.n;relation[type=enforcement][enforcement~"maxspeed|average_speed"](${bb})->.r;node(r.r:"device")->.d;(.n;.d;);out;`;
    for (const u of ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]) {
      try {
        const r = await fetch(u, { method: "POST", body: "data=" + encodeURIComponent(q), headers: { "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "HymerNav-navigacija/1.0 (osebna raba)" }, signal: AbortSignal.timeout(100000) });
        if (!r.ok) continue; const j = await r.json(); if (!j.elements) continue;
        const seen = new Set(), list = [];
        for (const e of j.elements) { if (!e.lat || seen.has(e.id)) continue; seen.add(e.id); const t = e.tags || {}; const dv = (t.direction || t["camera:direction"] || "") + "";
          list.push({ lat: Math.round(e.lat * 1e5) / 1e5, lon: Math.round(e.lon * 1e5) / 1e5, lim: parseInt(t.maxspeed, 10) || null, dir: /^\d+(\.\d+)?$/.test(dv) ? +dv % 360 : null }); }
        await env.REPORTS.put("cams:reg:" + k, JSON.stringify({ t: now, list }));
        await cPut(mk, { ok: now }, 7 * 86400); break;
      } catch (e) {}
    }
    return; // ena regija na zagon
  }
}
async function refreshOsmCams(env, force) {
  const now = Date.now();
  if (!force) { if (!slot(now, 30, 3)) return; const cur = await env.REPORTS.get("cams:osm", "json"); if (cur && now - cur.t < 24 * 3600e3) return; }
  const bb = "45.25,13.2,46.95,16.75";
  const q = `[out:json][timeout:60];(node[highway=speed_camera](${bb});node[enforcement~"maxspeed|average_speed"](${bb});)->.n;relation[type=enforcement][enforcement~"maxspeed|average_speed"](${bb})->.r;node(r.r:"device")->.d;(.n;.d;);out;`;
  for (const u of ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]) {
    try {
      const r = await fetch(u, { method: "POST", body: "data=" + encodeURIComponent(q), headers: { "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "HymerNav-navigacija/1.0 (osebna raba)" }, signal: AbortSignal.timeout(70000) });
      if (!r.ok) continue;
      const j = await r.json();
      if (!j.elements) continue;
      const seen = new Set(), list = [];
      for (const e of j.elements) { if (!e.lat || seen.has(e.id)) continue; seen.add(e.id); const dv = ((e.tags || {}).direction || "") + ""; list.push({ lat: Math.round(e.lat * 1e5) / 1e5, lon: Math.round(e.lon * 1e5) / 1e5, lim: parseInt((e.tags || {}).maxspeed, 10) || null, dir: /^\d+(\.\d+)?$/.test(dv) ? (+dv % 360) : null }); }
      if (!list.length) continue;
      await env.REPORTS.put("cams:osm", JSON.stringify({ t: now, list }));
      await cPut("cams:osm:meta", { ok: now }, 7 * 86400);
      return;
    } catch (e) {}
  }
}

const POI = {
  spar: { q: 'nwr["shop"]["brand"~"Spar",i](area.a);nwr["shop"]["name"~"^(inter|euro)?spar",i](area.a);', min: 40,
    kind: t => /interspar/i.test((t.name || "") + (t.brand || "")) ? "Interspar" : /express/i.test(t.name || "") ? "Spar Express" : /mini/i.test(t.name || "") ? "Spar mini" : "Spar" },
  casino: { q: 'nwr["amenity"="casino"](area.a);nwr["leisure"="adult_gaming_centre"](area.a);nwr["amenity"="gambling"](area.a);', min: 5,
    kind: t => t.amenity === "casino" ? "Igralnica" : "Igralni salon" },
};
async function refreshPoi(env, k, force) {
  const P = POI[k]; const mk = "poi:" + k + ":meta";
  const now = Date.now(); const meta = { try: now };
  if (!force) { if (!slot(now, 30, k === "spar" ? 13 : 19)) return; const cur = await env.REPORTS.get("poi:" + k, "json"); if (cur && now - cur.t < 7 * 864e5) return; }
  const q = `[out:json][timeout:90];area["ISO3166-1"="SI"][admin_level=2]->.a;(${P.q});out center tags;`;
  const errs = [];
  for (const u of ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]) {
    try {
      const r = await fetch(u, { method: "POST", body: "data=" + encodeURIComponent(q), headers: { "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "HymerNav-navigacija/1.0 (osebna raba)" }, signal: AbortSignal.timeout(100000) });
      if (!r.ok) { errs.push(u.split("/")[2] + " " + r.status); continue; } const j = await r.json(); if (!j.elements) { errs.push(u.split("/")[2] + " brez elementov " + (j.remark || "").slice(0, 80)); continue; }
      const list = [], seen = {};
      for (const e of j.elements) {
        const la = e.lat || (e.center && e.center.lat), lo = e.lon || (e.center && e.center.lon); if (!la) continue;
        const key = e.type + e.id; if (seen[key]) continue; seen[key] = 1; const t = e.tags || {};
        const a = [[t["addr:street"] || t["addr:place"], t["addr:housenumber"]].filter(Boolean).join(" "), t["addr:city"] || t["addr:place"] && t["addr:city"]].filter(Boolean).join(", ");
        list.push({ lat: Math.round(la * 1e5) / 1e5, lon: Math.round(lo * 1e5) / 1e5, n: (t.name || P.kind(t)).slice(0, 70), k: P.kind(t), a: a.slice(0, 90), c: (t["addr:city"] || "").slice(0, 40), o: (t.opening_hours || "").slice(0, 60) });
      }
      if (list.length < P.min) { errs.push(u.split("/")[2] + " samo " + list.length); continue; }
      await env.REPORTS.put("poi:" + k, JSON.stringify({ t: now, list }));
      meta.ok = now; await cPut(mk, meta, 7 * 86400); return;
    } catch (e) { errs.push(u.split("/")[2] + " " + String(e.message || e).slice(0, 60)); }
  }
  meta.err = errs.join("; "); await cPut(mk, meta, 7 * 86400);
}
async function refreshOsmSchools(env, force) {
  const now = Date.now();
  if (!force) { if (!slot(now, 30, 25)) return; const cur = await env.REPORTS.get("osm:schools", "json"); if (cur && now - cur.t < 7 * 864e5) return; }
  const bb = "45.25,13.2,46.95,16.75";
  const q = `[out:json][timeout:90];nwr[amenity~"^(school|kindergarten)$"](${bb});out center;`;
  for (const u of ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]) {
    try {
      const r = await fetch(u, { method: "POST", body: "data=" + encodeURIComponent(q), headers: { "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "HymerNav-navigacija/1.0 (osebna raba)" }, signal: AbortSignal.timeout(100000) });
      if (!r.ok) continue;
      const j = await r.json(); if (!j.elements) continue;
      const list = [];
      for (const e of j.elements) { const la = e.lat || (e.center && e.center.lat), lo = e.lon || (e.center && e.center.lon); if (!la) continue; const t = e.tags || {};
        list.push({ lat: Math.round(la * 1e5) / 1e5, lon: Math.round(lo * 1e5) / 1e5, k: t.amenity === "kindergarten" ? "v" : "s", n: (t.name || "").slice(0, 60) }); }
      if (list.length < 50) continue;
      await env.REPORTS.put("osm:schools", JSON.stringify({ t: now, list }));
      await cPut("osm:schools:meta", { ok: now }, 7 * 86400);
      return;
    } catch (e) {}
  }
}

// ---------- HERE Flexible Polyline (dekodiranje) ----------
function decodeFlexPoly(enc) {
  const T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
  const D = {}; for (let i = 0; i < T.length; i++) D[T[i]] = i;
  let i = 0;
  const uv = () => { let r = 0, sh = 0, c; do { c = D[enc[i++]]; r += (c & 31) * Math.pow(2, sh); sh += 5; } while (c & 32); return r; };
  const sv = () => { const u = uv(); return u % 2 ? -(u + 1) / 2 : u / 2; };
  uv(); // verzija
  const h = uv(), prec = h & 15, third = (h >> 4) & 7;
  const f = Math.pow(10, prec), out = [];
  let lat = 0, lon = 0;
  while (i < enc.length) { lat += sv(); lon += sv(); if (third) sv(); out.push([lat / f, lon / f]); }
  return out;
}


// ---------- preizkus NAP virov (za razvoj): KV "probe:req" = "vir1,vir2" -> "probe:res" ----------
async function napProbe(env) {
  const req = await env.REPORTS.get("probe:req"); if (!req) return;
  await env.REPORTS.delete("probe:req");
  const out = {};
  try {
    const token = await napToken(env);
    for (const feed of req.split(req.includes("\n") ? "\n" : ",").map(x => x.trim()).filter(Boolean)) {
      try {
        // "raw:X" = shrani surov odgovor v KV raw:X (za obdelavo drugje); "grep:X:regex" = izseki okoli zadetkov
        let mode = "head", f = feed, rx = null;
        if (feed.startsWith("url:")) { const u = feed.slice(4); if (!/^https:\/\/([a-z0-9.-]+\.gov\.si|nominatim\.openstreetmap\.org|photon\.komoot\.io)\//.test(u)) { out[feed] = { error: "ni dovoljeno" }; continue; }
          const r = await fetch(u, { headers: { Accept: "application/json", "User-Agent": "HymerNav-navigacija/1.0 (osebna aplikacija)", "Accept-Language": "sl" } }); const t = await r.text(); out[feed] = { status: r.status, len: t.length, head: t.slice(0, 6000) }; continue; }
        if (feed.startsWith("raw:")) { mode = "raw"; f = feed.slice(4); }
        else if (feed.startsWith("part:")) { // part:X:od:dolžina – prebere le del (pretočno), za ogromne vire
          const [f2, a0, n0] = feed.slice(5).split(":"); const r = await fetch(NAP + "/data/" + f2, { headers: { Authorization: "bearer " + token } });
          const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let pos = 0, acc = ""; const A = +a0, N = +n0;
          while (true) { const { value, done } = await rd.read(); if (done) break; const e = pos + value.length; if (e > A) acc += value.slice(Math.max(0, A - pos)); pos = e; if (acc.length >= N) { rd.cancel(); break; } }
          out[feed] = { status: r.status, enc: r.headers.get("content-encoding"), part: acc.slice(0, N) }; continue; }
        else if (feed.startsWith("grep:")) { mode = "grep"; const p = feed.slice(5); const i = p.indexOf(":"); f = p.slice(0, i); rx = new RegExp(p.slice(i + 1), "g"); }
        const r = await fetch(NAP + "/data/" + f, { headers: { Authorization: "bearer " + token } });
        if (mode === "raw") { const b = await r.arrayBuffer(); await env.REPORTS.put("raw:" + f, b, { expirationTtl: 86400 }); out[feed] = { status: r.status, len: b.byteLength, ct: r.headers.get("content-type") }; continue; }
        let buf = new Uint8Array(await r.arrayBuffer());
        if (buf[0] === 0x1f && buf[1] === 0x8b) buf = new Uint8Array(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
        const t = new TextDecoder().decode(buf);
        if (mode === "grep") { const hits = []; let m, n = 0; while ((m = rx.exec(t))) { n++; if (hits.length < 12) hits.push(t.slice(Math.max(0, m.index - 250), m.index + 350)); if (!m[0].length) rx.lastIndex++; } out[feed] = { status: r.status, len: t.length, n, hits }; }
        else out[feed] = { status: r.status, len: t.length, head: t.slice(0, 7000) };
      }
      catch (e) { out[feed] = { error: String(e.message || e) }; }
    }
  } catch (e) { out.error = String(e.message || e); }
  await env.REPORTS.put("probe:res", JSON.stringify(out), { expirationTtl: 3600 });
}


// ---------- NAP: cestne kamere, veter, počivališča (DATEX II, XML) ----------
async function napFetchText(env, feed) {
  let token = await napToken(env);
  let r = await fetch(NAP + "/data/" + feed, { headers: { Authorization: "bearer " + token } });
  if (r.status === 401) { await cDel("nap:token"); token = await napToken(env); r = await fetch(NAP + "/data/" + feed, { headers: { Authorization: "bearer " + token } }); }
  if (!r.ok) throw new Error("NAP " + feed + " " + r.status);
  let buf = new Uint8Array(await r.arrayBuffer());
  if (buf[0] === 0x1f && buf[1] === 0x8b) buf = new Uint8Array(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
  return new TextDecoder().decode(buf);
}
async function napCached(env, key, ttl, parse, feed) {
  if (!env.NAP_USER || !env.NAP_PASS) return { ok: false, list: [] };
  const c = await cGet(key, "json"); if (c && Date.now() - c.t < ttl * 1000) return c;
  try { const list = parse(await napFetchText(env, feed)); const out = { ok: true, t: Date.now(), list }; await cPut(key, out, Math.max(ttl * 4, 600)); return out; }
  catch (e) { return c || { ok: false, list: [], error: String(e.message || e) }; }
}
const xnum = (blk, tag) => { const m = blk.match(new RegExp("<(?:\\w+:)?" + tag + "(?:\\s[^>]*)?>\\s*([-\\d.]+)\\s*<")); return m ? +m[1] : null; };
function parseCameras(t) {
  const loc = {}; const rl = /<predefinedLocationReference[^>]*\sid="([^"]+)"[\s\S]*?<(?:\w+:)?latitude[^>]*>([-\d.]+)<\/(?:\w+:)?latitude>\s*<(?:\w+:)?longitude[^>]*>([-\d.]+)</g; let m;
  while ((m = rl.exec(t))) loc[m[1]] = [+(+m[2]).toFixed(5), +(+m[3]).toFixed(5)];
  const out = [], seen = {}; const rc = /<cameraId[^>]*>([^<]+)<\/cameraId>\s*<stillImageUrl[^>]*>([^<]+)<\/stillImageUrl>(?:\s*<cameraTitle[^>]*>\s*<values[^>]*>\s*<value lang="sl">([^<]*)<)?/g;
  while ((m = rc.exec(t))) { const p = loc[m[1]]; if (!p || seen[m[2]]) continue; seen[m[2]] = 1; out.push({ lat: p[0], lon: p[1], url: m[2], name: (m[3] || "").trim() }); }
  return out;
}
function parseWind(t) {
  const out = [];
  for (const blk of t.split(/<physicalQuantity[\s>]/).slice(1)) {
    const lat = xnum(blk, "latitude"), lon = xnum(blk, "longitude"); if (lat == null || lon == null) continue;
    const ws = blk.match(/<(?:\w+:)?windSpeed[^>]*>\s*<(?:\w+:)?windSpeed>([\d.]+)</), mx = blk.match(/<(?:\w+:)?maximumWindSpeed[^>]*>\s*<(?:\w+:)?windSpeed>([\d.]+)</);
    const tm = blk.match(/<(?:\w+:)?timeValue>([^<]+)</);
    out.push({ lat: +lat.toFixed(5), lon: +lon.toFixed(5), v: ws ? Math.round(+ws[1] * 3.6) : null, max: mx ? Math.round(+mx[1] * 3.6) : null, time: tm ? tm[1] : null });
  }
  return out;
}
function parseRest(t) {
  const out = [];
  for (const blk of t.split(/<parkingTable\s/).slice(1)) {
    const nm = blk.match(/<value lang="sl">([^<]+)</), lat = xnum(blk, "latitude"), lon = xnum(blk, "longitude");
    if (!nm || lat == null || lon == null) continue;
    const d = blk.match(/<description[\s\S]*?<value lang="sl">([^<]+)</);
    out.push({ name: nm[1].trim(), lat: +lat.toFixed(5), lon: +lon.toFixed(5), fuel: /bencinsk|OMV|Petrol|MOL|črpalk/i.test(d ? d[1] : nm[1]), food: /restavr|gostil|hran|bistro|kavarn|trgovin/i.test(d ? d[1] : "") });
  }
  return out;
}

// cron: vnaprej osveži predpomnilnik (veter na 4 min, kamere in počivališča na dan)
async function napWarm(env) {
  await napCached(env, "nap:wind", 240, parseWind, "b2b.wind.datexii33");
  await napCached(env, "nap:camsv", 86400, parseCameras, "b2b.cameras.datexii33");
  await napCached(env, "nap:rest", 86400, parseRest, "b2b.restareas.datexii33");
}

// ---------- zastoji na mejnih prehodih (NAP, uradno) ----------
async function borderDelays(env) {
  if (!env.NAP_USER || !env.NAP_PASS) return { ok: false, list: [] };
  const c = await cGet("nap:border", "json"); if (c) return c;
  const out = { ok: false, t: Date.now(), list: [] };
  try {
    let token = await napToken(env);
    let r = await fetch(NAP + "/data/b2b.borderdelays.geojson", { headers: { Authorization: "bearer " + token } });
    if (r.status === 401) { await cDel("nap:token"); token = await napToken(env); r = await fetch(NAP + "/data/b2b.borderdelays.geojson", { headers: { Authorization: "bearer " + token } }); }
    const j = await r.json();
    for (const f of j.features || []) {
      const p = f.properties || {}, g = (f.geometry || {}).coordinates || [];
      const n = v => (v == null || v === "" ? null : +v);
      out.list.push({ id: p.BorderCrossingId, name: p.BorderCrossingName || "", foreign: p.BorderCrossingForeignName || "", road: p.RoadName || p.Road || "",
        lat: +g[1], lon: +g[0], inCar: n(p.InboundCarDelaySeconds), outCar: n(p.OutboundCarDelaySeconds), inQ: n(p.InboundCarQueueMeters), outQ: n(p.OutboundCarQueueMeters),
        desc: (p.Description_i18n && p.Description_i18n.sl_SI) || p.Description || "", upd: p.Updated || null });
    }
    out.ok = true;
  } catch (e) { out.error = String(e.message || e); }
  await cPut("nap:border", out, out.ok ? 180 : 60);
  return out;
}


// lokalni čas v Sloveniji (za vsakodnevna obvestila)
function ljTime(ms) {
  const f = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Ljubljana", hour: "2-digit", minute: "2-digit", weekday: "short", year: "numeric", month: "2-digit", day: "2-digit", hour12: false });
  const o = {}; for (const x of f.formatToParts(new Date(ms))) o[x.type] = x.value;
  return { hh: +o.hour % 24, mm: +o.minute, dow: { Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6, Sun: 7 }[o.weekday], date: o.year + "-" + o.month + "-" + o.day };
}

async function ckOk(env, k) {
  const key = await env.REPORTS.get("cluster:key");
  return !!key && typeof k === "string" && k.length === key.length && k === key;
}
