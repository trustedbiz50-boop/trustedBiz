# TrustedBiz update: setup

## 1. Upload the files
Upload everything here to GitHub, keeping the `templates/` folder paths. New files: `mascot.py`, `console.py`, `docs_site.py`, `secrets_box.py`, `integrations.py` and the new templates (`_cartoon_css`, `_crest_css`, `_cartoon_legacy_css`, `dashboard`, `project`, ...). Render redeploys by itself. The old `templates/console.html` is unused and can be deleted.

## 2. Move the database to Neon (free)
Neon Free: 1 GB per project, 100 compute-hours a month, database sleeps after 5 idle minutes and wakes in a moment. The app now retries the first connection after a sleep.

**If you have data to keep (do this first):**
1. Render dashboard > your Postgres > Connections > copy the **External Database URL**.
2. neon.com > sign up > Projects page > **Import Data Assistant**. Paste that URL, press **Run checks**, then **Start import process**. It creates the Neon project and copies everything; your Render database is not touched.

**If you are starting fresh:** neon.com > New project (name: trustedbiz, Postgres 17).

Pick the region closest to your Render service (AWS US West 2 / Oregon if your service is in Oregon). Render dashboard > your web service > Settings > Region shows it.

3. In Neon open your project > **Connect**, turn **Connection pooling** ON, and copy the string. The host contains `-pooler`.
4. Render > your web service > Environment > set `DATABASE_URL` to that string > Save. Render redeploys.
5. Log in as admin and open `/admin/migrate-db` (only needed for a fresh database, harmless otherwise).
6. Open `/admin/db-check`. It must say `"provider": "neon"`, `"ok": true`, and show your user and project counts. If counts match what you expect, the move worked.
7. Only then delete the old Render Postgres.

Keep the connection string secret. Do not add a service that pings the database to keep it awake: that would burn your free compute hours.

## 3. Render environment
- `ADMIN_PASSWORD`: a strong new password. `TOKEN_KEY`: long random string, set once, never change. `APP_BASE_URL`: https://trustedbiz.co.ug
- Optional: `GOOGLE_CLIENT_ID/SECRET`, `GITHUB_CLIENT_ID/SECRET`, `GITLAB_CLIENT_ID/SECRET` (callback `https://trustedbiz.co.ug/oauth/<google|github|gitlab>/callback`).

## 4. Not tested on real services
Sign-in and Git deploys were tested with a simulated network. Neon was tested for the code path only (no live Neon here). After setup, test one deploy end to end.
