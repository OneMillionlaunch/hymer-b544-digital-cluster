// Generates the Web Push (VAPID) key pair for HymerNav notifications.
//   node tools/vapid-keys.mjs
// Then:  npx wrangler secret put VAPID_JWK            (paste the PRIVATE JWK line)
//        npx wrangler kv key put --binding REPORTS vapid:pub "<PUBLIC key>" --remote
const { subtle } = globalThis.crypto;
const kp = await subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
const jwk = await subtle.exportKey("jwk", kp.privateKey);
const raw = new Uint8Array(await subtle.exportKey("raw", kp.publicKey));
const b64u = b => Buffer.from(b).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
console.log("PRIVATE JWK (secret VAPID_JWK):\n" + JSON.stringify(jwk));
console.log("\nPUBLIC key (KV vapid:pub):\n" + b64u(raw));
