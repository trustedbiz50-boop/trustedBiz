"""
studio.py — TrustedBiz Video Studio (v0)
════════════════════════════════════════
A prompt box, a length slider and a seconds balance. Anyone can write the prompt
with any assistant (Daisy is one tap away); the Studio only turns a prompt into a
video job and keeps the books in *seconds of video*.

v0 runs in DEMO mode: the whole screen works, jobs are saved, nothing is charged,
and no real video is made. A real engine plugs in with register_provider(); the
page, the wallet and the job history do not change.

    import studio
    studio.register_provider("seedance", submit_fn)   # submit_fn(job: dict) -> result_url
    # then set STUDIO_PROVIDER=seedance in the environment
"""
import os

from flask import render_template, request, redirect, session, flash

MIN_S, MAX_S = 5, 30
RES_MULT = {480: 1, 720: 2}      # 720p burns about twice the seconds of a 480p draft
DAISY_URL = "https://daisy-qg1c.onrender.com"

_deps = None
_PROVIDERS = {}


def register_provider(name, submit_fn):
    """Hook for the real video engine. submit_fn(job_dict) must return a result URL."""
    _PROVIDERS[name] = submit_fn


def provider_name():
    return (os.environ.get("STUDIO_PROVIDER") or "demo").strip().lower()


def is_demo():
    return provider_name() == "demo"


def cost_seconds(length, res):
    return int(length) * RES_MULT.get(int(res), 2)


def _q(sql, params=()):
    return _deps["db_fetchone"](_deps["q"](sql), params)


def _qa(sql, params=()):
    return _deps["db_fetchall"](_deps["q"](sql), params)


def _x(sql, params=()):
    return _deps["db_execute"](_deps["q"](sql), params)


def _ensure_tables():
    pg = bool(_deps.get("USE_POSTGRES"))
    pk = "SERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    ts = "TIMESTAMP" if pg else "DATETIME"
    for sql in (
        f"CREATE TABLE IF NOT EXISTS studio_wallet (user_id INTEGER PRIMARY KEY, seconds INTEGER DEFAULT 0)",
        f"CREATE TABLE IF NOT EXISTS studio_jobs (id {pk}, user_id INTEGER, prompt TEXT, length_s INTEGER, "
        f"resolution INTEGER, aspect TEXT DEFAULT '9:16', status TEXT DEFAULT 'queued', provider TEXT, "
        f"charged INTEGER DEFAULT 0, result_url TEXT, error TEXT, created_at {ts} DEFAULT CURRENT_TIMESTAMP)",
    ):
        _x(sql)


def balance(uid):
    r = _q("SELECT seconds FROM studio_wallet WHERE user_id=?", (uid,))
    return int(r["seconds"]) if r else 0


def grant(uid, seconds):
    if _q("SELECT user_id FROM studio_wallet WHERE user_id=?", (uid,)):
        _x("UPDATE studio_wallet SET seconds = seconds + ? WHERE user_id=?", (int(seconds), uid))
    else:
        _x("INSERT INTO studio_wallet (user_id, seconds) VALUES (?, ?)", (uid, int(seconds)))


def init_studio(app, deps):
    global _deps
    _deps = deps
    login_required = deps["login_required"]
    admin_required = deps["admin_required"]
    try:
        _ensure_tables()
    except Exception as e:           # never stop the site from booting over the Studio
        print("studio tables:", e)

    def _ctx(**kw):
        return dict(current_user=deps["get_current_user"](), paid_count=0, demo=is_demo(),
                    daisy_url=DAISY_URL, min_s=MIN_S, max_s=MAX_S, **kw)

    @app.route("/studio")
    @login_required
    def studio_home():
        uid = session["user_id"]
        jobs = [dict(j) for j in _qa("SELECT * FROM studio_jobs WHERE user_id=? ORDER BY id DESC LIMIT 12", (uid,))]
        return render_template("studio.html", **_ctx(bal=balance(uid), jobs=jobs))

    @app.route("/studio/make", methods=["POST"])
    @login_required
    def studio_make():
        uid = session["user_id"]
        prompt = (request.form.get("prompt") or "").strip()
        try:
            length = int(request.form.get("length") or 10)
            res = int(request.form.get("resolution") or 480)
        except ValueError:
            length, res = 0, 0
        if len(prompt) < 15 or len(prompt) > 1500:
            flash("Write your prompt in 15 to 1,500 characters. Tap a quick start if you're not sure.", "error")
            return redirect("/studio")
        if not (MIN_S <= length <= MAX_S) or res not in RES_MULT:
            flash(f"Pick a length from {MIN_S} to {MAX_S} seconds.", "error")
            return redirect("/studio")
        cost = cost_seconds(length, res)
        name = provider_name()
        if not is_demo():
            if name not in _PROVIDERS:
                flash("The video engine isn't connected yet. Please try again soon.", "error")
                return redirect("/studio")
            if balance(uid) < cost:
                flash(f"This video needs {cost} seconds and you have {balance(uid)}. Ask on WhatsApp to top up.", "error")
                return redirect("/studio")
        jid = _deps["db_insert"](
            _deps["q"]("INSERT INTO studio_jobs (user_id, prompt, length_s, resolution, aspect, status, provider, charged) "
                       "VALUES (?,?,?,?,?,?,?,?)"),
            (uid, prompt, length, res, "9:16", "demo" if is_demo() else "queued", name, 0 if is_demo() else cost))
        if not is_demo():
            _x("UPDATE studio_wallet SET seconds = seconds - ? WHERE user_id=?", (cost, uid))
            try:
                url = _PROVIDERS[name](dict(id=jid, prompt=prompt, length_s=length, resolution=res, aspect="9:16"))
                _x("UPDATE studio_jobs SET status='done', result_url=? WHERE id=?", (url, jid))
            except Exception as e:                     # refund on failure
                _x("UPDATE studio_wallet SET seconds = seconds + ? WHERE user_id=?", (cost, uid))
                _x("UPDATE studio_jobs SET status='failed', error=?, charged=0 WHERE id=?", (str(e)[:300], jid))
        return redirect(f"/studio/job/{jid}")

    @app.route("/studio/job/<int:jid>")
    @login_required
    def studio_job(jid):
        job = _q("SELECT * FROM studio_jobs WHERE id=? AND user_id=?", (jid, session["user_id"]))
        if not job:
            flash("Video not found.", "error")
            return redirect("/studio")
        return render_template("studio_job.html", **_ctx(job=dict(job), bal=balance(session["user_id"])))

    @app.route("/admin/studio/grant", methods=["GET", "POST"])
    @admin_required
    def studio_grant():
        msg = ""
        if request.method == "POST":
            email = (request.form.get("email") or "").strip().lower()
            try:
                secs = int(request.form.get("seconds") or 0)
            except ValueError:
                secs = 0
            u = _q("SELECT id, name FROM users WHERE lower(email)=?", (email,))
            if not u or secs == 0 or abs(secs) > 100000:
                msg = "No such user, or the seconds are not valid."
            else:
                grant(u["id"], secs)
                msg = f"Done. {u['name']} now has {balance(u['id'])} seconds."
        return render_template("studio_grant.html", **_ctx(msg=msg))
