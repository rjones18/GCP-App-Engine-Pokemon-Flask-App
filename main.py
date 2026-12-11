import logging
import os
import re
import time

from flask import Flask, jsonify, render_template, request

import pokeapi

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# Appended to static and API URLs so browsers fetch fresh files after each deploy
# while still caching aggressively within one.
APP_VERSION = os.environ.get("GAE_VERSION") or f"dev-{int(time.time())}"


@app.context_processor
def inject_version():
    return {"app_version": APP_VERSION}

# Allowed characters after normalization; anything else never reaches PokeAPI.
VALID_QUERY = re.compile(r"^[a-z0-9-]{1,40}$")
ASSET_HOST = "https://raw.githubusercontent.com"

CSP = "; ".join([
    "default-src 'self'",
    f"img-src 'self' {ASSET_HOST}",
    f"media-src {ASSET_HOST}",
    "script-src 'self'",
    "style-src 'self'",
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'none'",
    "form-action 'self'",
])


@app.after_request
def security_headers(resp):
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return resp


def _cached(resp, seconds=86400):
    resp.headers["Cache-Control"] = f"public, max-age={seconds}"
    return resp


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/team")
def team_page():
    return render_template("team.html")


@app.route("/browse")
def browse_page():
    return render_template("browse.html")


@app.route("/quiz")
def quiz_page():
    return render_template("quiz.html")


@app.route("/api/team")
def team():
    raw = [q for q in request.args.get("members", "").split(",") if q.strip()]
    if len(raw) > pokeapi.MAX_TEAM:
        return jsonify(error=f"A team can have at most {pokeapi.MAX_TEAM} Pokémon."), 400
    slugs = [pokeapi.normalize(q) for q in raw]
    if any(not VALID_QUERY.match(s) for s in slugs):
        return jsonify(error="Invalid Pokémon name in team."), 400

    def load(slug):
        try:
            return pokeapi.team_member(slug), None
        except pokeapi.NotFound:
            return None, {"query": slug, "error": "Pokémon not found"}

    try:
        results = list(pokeapi._pool.map(load, slugs))
        members = [m for m, _ in results if m]
        errors = [e for _, e in results if e]
        analysis = pokeapi.analyze_team(members) if members else None
    except pokeapi.UpstreamError:
        app.logger.exception("PokeAPI request failed for team %s", slugs)
        return jsonify(error="PokeAPI is unavailable right now. Try again in a moment."), 502
    return _cached(jsonify(members=members, errors=errors, analysis=analysis), seconds=3600)


@app.route("/api/pokemon/<path:query>")
def pokemon(query):
    slug = pokeapi.normalize(query)
    if not VALID_QUERY.match(slug):
        return jsonify(error="Search by Pokémon name or Pokédex number."), 400
    try:
        return _cached(jsonify(pokeapi.get_card(slug)))
    except pokeapi.NotFound as e:
        suggestions = e.args[0] if e.args and isinstance(e.args[0], list) else []
        return jsonify(error="Pokémon not found", suggestions=suggestions), 404
    except pokeapi.UpstreamError:
        app.logger.exception("PokeAPI request failed for %s", slug)
        return jsonify(error="PokeAPI is unavailable right now. Try again in a moment."), 502


@app.route("/api/moves/<path:query>")
def moves(query):
    slug = pokeapi.normalize(query)
    game = request.args.get("game") or None
    if not VALID_QUERY.match(slug) or (game and not VALID_QUERY.match(game)):
        return jsonify(error="Invalid Pokémon or game."), 400
    try:
        return _cached(jsonify(pokeapi.get_moves(slug, game)))
    except pokeapi.NotFound:
        return jsonify(error="Pokémon not found"), 404
    except pokeapi.UpstreamError:
        app.logger.exception("PokeAPI moves request failed for %s", slug)
        return jsonify(error="PokeAPI is unavailable right now. Try again in a moment."), 502


@app.route("/api/search")
def search():
    q = request.args.get("q", "")
    if len(q) > 40:
        return jsonify(results=[])
    try:
        return _cached(jsonify(results=pokeapi.search(q)), seconds=3600)
    except pokeapi.UpstreamError:
        app.logger.exception("PokeAPI search index unavailable")
        return jsonify(results=[]), 502


if __name__ == "__main__":
    # Local development only; App Engine runs gunicorn (see app.yaml). Port 5000 is avoided
    # because macOS's AirPlay Receiver listens there and answers with 403 Forbidden.
    app.run(debug=True, port=int(os.environ.get("PORT", 5001)))
