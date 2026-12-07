#!/usr/bin/env bash
# =============================================================================
# Menue-Update fuer CocktailBot
# -----------------------------------------------------------------------------
# Holt die neueste Version aus Git und startet den Dienst neu. Live-Daten
# bleiben erhalten. Zusaetzlich werden NEUE Standard-Rezepte/-Zutaten rein
# additiv ergaenzt (bestehende Eintraege werden nie veraendert oder geloescht).
#
# Dieses Skript ist die EINZIGE Quelle und liegt im Repo unter
# scripts/cocktailbot-update.sh. Beim Update kopiert es sich selbst nach
# /usr/local/bin/, bleibt also kuenftig automatisch aktuell.
#
# Aufruf durch die App:  sudo -n /usr/local/bin/cocktailbot-update.sh check|apply
# Laeuft als root; git selbst als App-Benutzer.
# =============================================================================
set -Eeuo pipefail
CONF=/etc/cocktailbot/update.conf
[ -r "$CONF" ] && . "$CONF"
[ -r /etc/cocktailbot/update.env ] && . /etc/cocktailbot/update.env   # optional: GH_UPDATE_TOKEN
: "${APP_DIR:?APP_DIR fehlt}"; : "${APP_USER:?APP_USER fehlt}"
: "${BRANCH:=main}"; : "${SERVICE:=cocktailbot}"
: "${REPO_URL:=https://github.com/n3rdz/n3rdzBot.git}"

# Bei privatem Repo: Token aus update.env in die URL einsetzen.
AUTH_URL="$REPO_URL"
if [ -n "${GH_UPDATE_TOKEN:-}" ]; then
  AUTH_URL="https://x-access-token:${GH_UPDATE_TOKEN}@${REPO_URL#https://}"
fi

run_git(){ sudo -u "$APP_USER" git -C "$APP_DIR" -c safe.directory="$APP_DIR" "$@"; }

DATA="$APP_DIR/cocktailbot/data"
# Diese Dateien sind Nutzer-Daten und werden beim Update NICHT ueberschrieben.
LIVE_FILES="recipes.json ingredients.json pumps.json settings.json stats.json"
# Fuer diese Dateien gilt zusaetzlich die additive Standard-Uebernahme.
MERGE_FILES="recipes.json ingredients.json"

case "${1:-check}" in
  check)
    run_git fetch --quiet "$AUTH_URL" "$BRANCH" 2>/dev/null || true
    LOCAL="$(run_git rev-parse HEAD 2>/dev/null || echo '')"
    REMOTE="$(run_git rev-parse FETCH_HEAD 2>/dev/null || echo '')"
    BEHIND="$(run_git rev-list --count "${LOCAL}..${REMOTE}" 2>/dev/null || echo 0)"
    CUR="$(tr -d '[:space:]' < "$APP_DIR/VERSION" 2>/dev/null || echo '?')"
    LAT="$(run_git show "FETCH_HEAD:VERSION" 2>/dev/null | tr -d '[:space:]' || echo '')"
    LOG="$(run_git log --pretty=format:'%h %s' "${LOCAL}..${REMOTE}" 2>/dev/null | head -20 || true)"
    python3 - "$CUR" "$LAT" "$BEHIND" "$LOG" <<'PY'
import json, sys
cur, lat, behind, log = (sys.argv + ["", "", "0", ""])[1:5]
print(json.dumps({"current": cur or "?", "latest": lat or cur or "?",
                  "behind": int(behind or 0), "log": log}))
PY
    ;;
  apply)
    BAK="$(mktemp -d)"
    # 1) Live-Daten dateiweise sichern (nicht den ganzen Ordner -> data/ kommt
    #    frisch aus Git, inkl. evtl. neuer Standard-Inhalte).
    for f in $LIVE_FILES; do
      [ -f "$DATA/$f" ] && cp -a "$DATA/$f" "$BAK/$f" || true
    done

    # 2) Code auf neueste Version.
    run_git fetch --quiet "$AUTH_URL" "$BRANCH"
    run_git reset --hard FETCH_HEAD

    # 3) Updater kuenftig selbst aktuell halten.
    if [ -f "$APP_DIR/scripts/cocktailbot-update.sh" ]; then
      install -m 755 "$APP_DIR/scripts/cocktailbot-update.sh" \
              /usr/local/bin/cocktailbot-update.sh 2>/dev/null || true
    fi

    # 4) Nutzer-Daten ohne Zusammenfuehrung: Live hat Vorrang.
    for f in pumps.json settings.json stats.json; do
      [ -f "$BAK/$f" ] && cp -a "$BAK/$f" "$DATA/$f" || true
    done

    # 5) Rezepte/Zutaten: additive Uebernahme. Nach dem reset liegt in $DATA der
    #    Git-Soll-Stand -> als "canonical"; $BAK sind die Live-Daten.
    if sudo -u "$APP_USER" python3 "$APP_DIR/cocktailbot/merge_defaults.py" \
            --canonical "$DATA" --live "$BAK" --out "$DATA"; then
      :
    else
      echo "[update] Merge fehlgeschlagen - Live-Daten bleiben unveraendert." >&2
      for f in $MERGE_FILES; do
        [ -f "$BAK/$f" ] && cp -a "$BAK/$f" "$DATA/$f" || true
      done
    fi

    rm -rf "$BAK"
    chown -R "$APP_USER":"$APP_USER" "$APP_DIR"
    systemctl restart "$SERVICE"
    echo '{"ok":true}'
    ;;
  *) echo "usage: $0 check|apply" >&2; exit 2 ;;
esac
