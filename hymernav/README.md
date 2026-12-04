# HymerNav – navigation web app (and remote control for the digital cluster)

**HymerNav** is a Waze-style navigation app that runs in the phone's browser – nothing to install from an app store. It was built for a 1991 Hymer B544 motorhome and also works as the remote control for the [digital instrument cluster](../README.md) in this repository.

The app is in **English and Slovenian** (Settings → *Jezik / Language*). Slovenian phones start in Slovenian, all others in English.

## What it does

- Turn-by-turn navigation with voice guidance, lane hints and a 3D map (MapLibre + OpenFreeMap)
- **Motorhome routing** – height, width, length and weight are taken into account (HERE API), low bridges and restrictions are flagged
- Fuel stations and prices along the route, cheapest station off the motorway
- Speed cameras, live traffic and roadworks (Slovenia: DARS / NAP), reports from other drivers (police, accident, jam, hazard …)
- Weather warnings on the route (storms, heavy rain, strong wind / bora)
- Border waiting times, tolls and vignette hints for neighbouring countries
- Parking timer, "where is my car", departure reminders with push notifications
- Driving statistics, trip log with mileage export, multi-stop route optimisation
- **Cluster control**: send the route to the cluster, change themes, pages, the right-hand info panels, radio, service reminders, language and security alerts

> Many data sources (DARS/NAP traffic, goriva.si fuel prices, border cameras) are **Slovenian**. Routing and maps work everywhere.

## How it runs

Everything runs on a **free Cloudflare account**:

| Part | File |
|---|---|
| Worker (server: reports, routes, push, cluster link, serves the app) | `worker.js` |
| App page (stored in KV as `app:index`) | `index.html` |
| "Follow my trip" share page (KV `app:share`) | `share.html` |
| Config | `wrangler.toml` |

## Set up your own copy

You need Node.js and a free Cloudflare account.

```bash
cd hymernav
npx wrangler login
npx wrangler kv namespace create REPORTS        # paste the id into wrangler.toml
npx wrangler deploy                              # prints your https://hymernav.<you>.workers.dev address

# upload the app pages into KV
npx wrangler kv key put --binding REPORTS app:index --path index.html --remote
npx wrangler kv key put --binding REPORTS app:share --path share.html --remote
```

Open `https://hymernav.<you>.workers.dev` on your phone and add it to the home screen (Share → *Add to Home Screen*).

### Optional keys (Cloudflare secrets)

| Secret | What for | Where to get it |
|---|---|---|
| `HERE_KEY` | motorhome routing and speed limits | free developer account at developer.here.com |
| `NAP_USER`, `NAP_PASS` | live traffic in Slovenia | free registration at nap.si |
| `VAPID_JWK` | push notifications | run `node tools/vapid-keys.mjs` (also put the public key into KV `vapid:pub`) |
| `VAPID_SUB` | contact for push services | e.g. `mailto:you@example.com` |

Set a secret with `npx wrangler secret put HERE_KEY`. Without these keys the app still works, just without those features.

### Connect the cluster

On the Raspberry Pi put your Worker address into `~/cockpit/nastavitve.json`:

```json
{"kontakt": false, "smer": "https://hymernav.<you>.workers.dev"}
```

The cluster shows a 6-digit **code for Smer/HymerNav**. In the app open **Cluster → Connect** and type the code. Each cluster is paired with its own phones only.

## Updating the app

Upload a new `index.html` to KV again (`app:index`). Open apps show "New app version" and reload when you tap it.

## Notes

- Map data © OpenStreetMap contributors, map tiles OpenFreeMap. Please respect the usage policies of OpenStreetMap / Nominatim / Overpass and the other data providers.
- Speed camera warnings are for information only. Drive by the road signs.
- Not affiliated with Hymer, DARS or any data provider.
