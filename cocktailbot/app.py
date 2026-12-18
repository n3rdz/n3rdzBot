"""CocktailBot - eigenstaendige Steuer- und Bedien-App.

Flask-Backend: liefert die Touch-Oberflaeche und eine JSON-API. Die gleiche API
dient auch als Webhook, um jeden Cocktail per HTTP auszuloesen.

Start (Entwicklung/PC):   COCKTAILBOT_MOCK_GPIO=1 python -m cocktailbot.app
Start (Pi 5):             python -m cocktailbot.app
"""

from __future__ import annotations

import os
import re
import time
import glob
import random
import json as _json
import smtplib
import ssl
import subprocess
import threading
import zipfile
from datetime import datetime
from email.message import EmailMessage

from flask import Flask, jsonify, request, render_template, abort, Response, send_file, make_response

from .core import storage
from .core.dosing import build_plan, is_available, calc_abv
from .core.preparation import PreparationManager
from .core.payments import PaymentManager
from .hardware.pumps import PumpController
from .hardware.leds import LedController
from .hardware.wled import WledController
from .hardware.osc import OscController

try:
    import qrcode  # auf dem Pi: apt install python3-qrcode
    from qrcode.image.svg import SvgPathImage
    _QR = True
except Exception:
    _QR = False

app = Flask(__name__)

# --- Pfade / Version -----------------------------------------------------
_PKG_DIR = os.path.dirname(os.path.abspath(__file__))     # .../cocktailbot
APP_ROOT = os.path.dirname(_PKG_DIR)                        # Projekt-/Git-Wurzel
UPDATE_SCRIPT = "/usr/local/bin/cocktailbot-update.sh"
_IMG_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".avif")


def app_version() -> str:
    try:
        with open(os.path.join(APP_ROOT, "VERSION"), "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except Exception:
        return "?"


# --- globale Objekte -----------------------------------------------------
def get_settings() -> dict:
    return storage.load("settings", {})


class StatusNotifier:
    """Meldet Zustaende gleichzeitig an die Pico-LED und an WLED."""

    def __init__(self, leds: LedController, wled: WledController,
                 osc: "OscController | None" = None):
        self.leds = leds
        self.wled = wled
        self.osc = osc or OscController()

    def ready(self):
        self.leds.ready(); self.wled.trigger("ready"); self.osc.trigger("ready")

    def busy(self):
        self.leds.busy(); self.wled.trigger("busy"); self.osc.trigger("busy")

    def error(self):
        self.leds.error(); self.wled.trigger("error"); self.osc.trigger("error")

    def done(self):
        self.wled.trigger("done"); self.osc.trigger("done")

    def blink(self, r=255, g=0, b=0):
        self.leds.blink(r, g, b)

    def color(self, r, g, b):
        self.leds.color(r, g, b)

    def off(self):
        self.leds.off()


_settings = get_settings()
pumps_ctl = PumpController(active_low=_settings.get("active_low", True))
leds_ctl = LedController(
    enabled=_settings.get("led_enabled", False),
    port=_settings.get("pico_port", "/dev/ttyACM0"),
)
_wcfg = _settings.get("wled", {}) or {}
wled_ctl = WledController(enabled=_wcfg.get("enabled", False),
                          status_urls=_wcfg.get("status", {}))
_ocfg = _settings.get("osc", {}) or {}
osc_ctl = OscController(enabled=_ocfg.get("enabled", False), host=_ocfg.get("host", ""),
                        port=_ocfg.get("port", 8000), addresses=_ocfg.get("addresses", {}))
notifier = StatusNotifier(leds_ctl, wled_ctl, osc_ctl)
prep = PreparationManager(pumps_ctl, notifier, get_settings)
payments = PaymentManager()
notifier.ready()


# --- Preislogik (serverseitig, deckungsgleich mit dem Frontend) ----------
def price_for(recipe: dict, size_ml: float):
    # Liefert immer den konfigurierten Preis (oder None, wenn keiner gesetzt ist).
    # Ob kassiert wird, entscheidet der PayPal-Kassenmodus; ob Preise auf der
    # Gästekarte stehen, entscheidet prices.show_menu.
    p = get_settings().get("prices", {}) or {}
    rid = int(recipe["id"])
    if rid in [int(x) for x in p.get("free", [])]:
        return 0.0
    cat = recipe.get("category", "cocktails")
    size = int(size_ml)

    def pick(v):
        try:
            return float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            return None
    for v in (p.get("category_size", {}).get(f"{cat}|{size}"),
              p.get("recipe_size", {}).get(f"{rid}|{size}"),
              p.get("recipe", {}).get(str(rid)),
              p.get("category_default", {}).get(cat)):
        r = pick(v)
        if r is not None:
            return r
    return None


def paypal_enabled() -> bool:
    return bool((get_settings().get("paypal", {}) or {}).get("enabled"))


def paypal_active_mode() -> str:
    """Gewaehlte Umgebung aus den App-Einstellungen; sonst ENV-Standard."""
    m = ((get_settings().get("paypal", {}) or {}).get("mode") or "").strip().lower()
    return m if m in ("sandbox", "live") else payments.default_mode


def paypal_test_mode() -> bool:
    cfg = get_settings().get("paypal", {}) or {}
    return payments.effective_test_mode(cfg.get("test_mode", True), paypal_active_mode())


def _lan_ip() -> str:
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def return_base() -> str:
    """Basis-URL fuer PayPal-Rueckleitung (Danke-Seite), vom Handy erreichbar."""
    cfg = get_settings().get("paypal", {}) or {}
    base = (cfg.get("public_base") or "").strip().rstrip("/")
    if base:
        return base
    port = int(os.environ.get("COCKTAILBOT_PORT", get_settings().get("port", 3000)))
    return f"http://{_lan_ip()}:{port}"


# --- Hilfen --------------------------------------------------------------
def _api_token() -> str:
    return str(get_settings().get("api_token", "") or "")


def _check_token() -> bool:
    """Prueft optionales API-Token (Header X-API-Token oder ?token=)."""
    token = _api_token()
    if not token:
        return True  # kein Token gesetzt -> offen im lokalen Netz
    given = request.headers.get("X-API-Token") or request.args.get("token") or ""
    if request.is_json:
        given = given or (request.get_json(silent=True) or {}).get("token", "")
    return given == token


def _enrich_recipes() -> list[dict]:
    recipes = storage.load("recipes", [])
    ingredients = storage.load("ingredients", [])
    pumps = storage.load("pumps", [])
    settings = get_settings()
    default_size = float(settings.get("default_size_ml", 300))
    ing_by_id = {int(i["id"]): i for i in ingredients}

    def _pos_cost(p):
        ing = ing_by_id.get(int(p["ingredient_id"])) or {}
        amt = float(p.get("amount_ml", 0) or 0)
        unit = str(ing.get("unit") or "ml").lower()
        if unit in ("", "ml"):
            return amt / 1000.0 * float(ing.get("price_per_liter", 0) or 0)
        return amt * float(ing.get("price_per_unit", 0) or 0)   # €/Stück, €/g, …

    out = []
    for r in recipes:
        plan = build_plan(r, default_size, 1.0, ingredients, pumps)
        cost = sum(_pos_cost(p) for p in r.get("ingredients", []))
        out.append({
            **r,
            "abv": calc_abv(r, ingredients),
            "available": plan.ok,
            "hardware_ok": plan.hardware_ok,   # False -> ganz ausblenden
            "hidden": not plan.hardware_ok,
            "issues": plan.errors,
            "cost_eur": round(cost, 2),
        })
    return out


# --- Seiten --------------------------------------------------------------
@app.route("/")
def index():
    # Version an die Vorlage geben -> Cache-Busting der statischen Dateien.
    # Startseite selbst nie cachen, damit das ?v=<Version> immer aktuell ist.
    resp = make_response(render_template("index.html", version=app_version()))
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


@app.get("/menu")
def menu():
    """Partykarte: schlichte, teil-/druckbare Getraenkekarte."""
    recipes = _enrich_recipes()
    settings = get_settings()
    _pr = settings.get("prices", {}) or {}
    # Gästekarte: Preise zeigen, wenn im Partyplaner aktiviert (Fallback: alte
    # prices.enabled-Einstellung).
    prices_on = bool(_pr.get("show_menu", _pr.get("enabled")))
    default_size = settings.get("default_size_ml", 300)
    # Gleiche Einstellung wie auf der Füllstand-/Übersichtsseite: ist sie aktiv,
    # verschwinden aktuell nicht verfügbare Drinks auch auf der Gästekarte.
    hide_unavailable = bool(settings.get("hide_unavailable"))
    # Angebot (kuratierte Auswahl aus dem Partyplaner)
    _off = settings.get("offer", {}) or {}
    offer_on = bool(_off.get("enabled"))
    offer_ids = {int(x) for x in (_off.get("ids") or [])}
    def _offered(r):
        return (not offer_on) or (int(r.get("id")) in offer_ids)
    cats = [("cocktails", "Cocktails"), ("alkoholfrei", "Alkoholfrei"),
            ("shots", "Shots")]
    import html as _html
    import json as _json
    _ings = storage.load("ingredients", [])
    ing_name = {int(i["id"]): i.get("name", "?") for i in _ings}
    ing_unit = {int(i["id"]): str(i.get("unit") or "ml").lower() for i in _ings}
    _unit_lbl = {"ml": "ml", "g": "g", "stk": "Stück", "el": "EL", "tl": "TL"}

    def _fmt_qty(iid, ml):
        u = ing_unit.get(int(iid), "ml")
        if u in ("", "ml"):
            return ""
        v = float(ml or 0)
        s = (f"{v:.0f}" if v == int(v) else f"{v:.1f}").replace(".", ",")
        return f"{s} {_unit_lbl.get(u, u)}"
    details = {}                                   # Rezept-Details fuer das Popup
    tabs = ""
    sections = ""
    first = True
    for ckey, clabel in cats:
        items = [r for r in recipes if (r.get("category") or "cocktails") == ckey
                 and not r.get("hidden") and _offered(r)
                 and (r.get("available") or not hide_unavailable)]
        if not items:
            continue
        tabs += f"<button class='tab{' active' if first else ''}' data-cat='{ckey}'>{clabel}</button>"
        rows = ""
        for r in sorted(items, key=lambda x: x.get("sort_order", 0)):
            pr = price_for(r, default_size)
            price = ""
            if prices_on and pr is not None:
                price = ("Gratis" if pr == 0 else f"{pr:.2f} €".replace(".", ","))
            avail = "" if r.get("available") else " <span class='out'>(zzt. aus)</span>"
            abv = f" · {r['abv']}%" if r.get("abv") else ""
            img = ""
            if r.get("image"):
                # Bild ueber den endungsunabhaengigen Resolver; faellt es aus,
                # wird das <img> per onerror ausgeblendet (dann nur Text).
                img = (f"<img class='thumb' src='/img/cocktail/{r['image']}' "
                       f"alt='' loading='lazy' onerror=\"this.style.display='none'\">")
            # Suchtext (Name + Beschreibung) klein geschrieben als data-Attribut.
            s = _html.escape((r.get("name", "") + " " + r.get("description", "")).lower(),
                             quote=True)
            # Zutaten-Uebersicht fuer das Popup (Name + Anteil in %).
            ri = r.get("ingredients", [])
            # Anteil nur aus flüssigen (ml-)Zutaten; Stück/g bekommen Mengenangabe
            tot = sum(float(x.get("amount_ml", 0) or 0) for x in ri
                      if ing_unit.get(int(x["ingredient_id"]), "ml") in ("", "ml")) or 1.0
            parts = []
            for x in ri:
                iid = int(x["ingredient_id"])
                counted = ing_unit.get(iid, "ml") not in ("", "ml")
                parts.append({
                    "name": ing_name.get(iid, "?"),
                    "pct": 0 if counted else round(float(x.get("amount_ml", 0) or 0) / tot * 100),
                    "qty": _fmt_qty(iid, x.get("amount_ml")) if counted else "",
                    "manual": bool(x.get("manual")) or counted,
                })
            details[r["id"]] = {
                "name": r.get("name", ""), "desc": r.get("description", ""),
                "abv": r.get("abv"), "image": r.get("image", ""),
                "price": price, "available": bool(r.get("available")),
                "parts": parts,
                "instr": [i for i in (r.get("instructions") or []) if str(i).strip()],
            }
            rows += (f"<div class='item' data-s=\"{s}\" data-id='{r['id']}'>{img}"
                     f"<div class='it-main'>"
                     f"<div class='it-name'>{r['name']}{avail}</div>"
                     f"<div class='it-desc'>{r.get('description','')}{abv}</div></div>"
                     f"<div class='it-price'>{price}</div>"
                     f"<div class='chev'>›</div></div>")
        style = "" if first else " style='display:none'"
        sections += f"<section class='sec' data-cat='{ckey}'{style}><h2>{clabel}</h2>{rows}</section>"
        first = False
    html = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Getränkekarte</title>
<style>
  body{{margin:0;background:#0d0f0a;color:#f2f5e9;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
  .wrap{{max-width:620px;margin:0 auto;padding:28px 20px}}
  .brand{{text-align:center;font-size:30px;font-weight:800;margin-bottom:4px}}
  .brand span{{color:#c6ff00}}
  .sub{{text-align:center;color:#9aa285;margin-bottom:22px}}
  h2{{color:#c6ff00;border-bottom:1px solid #2a3018;padding-bottom:6px;margin:26px 0 10px;font-size:20px}}
  .item{{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:9px 2px;border-bottom:1px solid #1a1e12;cursor:pointer}}
  .item:active{{background:#15180f}}
  .thumb{{width:56px;height:56px;object-fit:cover;border-radius:12px;flex:none;background:#1a1e12}}
  .it-main{{flex:1;min-width:0}}
  .chev{{color:#6f7a58;font-size:22px;font-weight:700;flex:none;line-height:1}}
  .it-name{{font-weight:700;font-size:17px}} .it-desc{{color:#9aa285;font-size:14px;margin-top:2px}}
  .it-price{{font-weight:800;color:#c6ff00;white-space:nowrap}}
  .out{{color:#ff5a4d;font-size:13px;font-weight:600}}
  .tabs{{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin:0 0 12px}}
  .tab{{background:#1b1f14;color:#cfd8bd;border:1px solid #2a3018;border-radius:999px;
        padding:9px 18px;font-size:15px;font-weight:700;cursor:pointer}}
  .tab.active{{background:#c6ff00;color:#0d0f0a;border-color:#c6ff00}}
  .search{{display:block;width:100%;box-sizing:border-box;margin:0 0 20px;padding:12px 14px;
           border-radius:12px;border:1px solid #2a3018;background:#15180f;color:#f2f5e9;font-size:16px}}
  .search::placeholder{{color:#6f7a58}}
  #empty{{display:none;text-align:center;color:#9aa285;padding:34px 0}}
  .modal{{position:fixed;inset:0;background:rgba(0,0,0,.6);display:none;align-items:flex-end;
          justify-content:center;z-index:50}}
  .modal.show{{display:flex}}
  .sheet{{background:#15180f;border:1px solid #2a3018;border-radius:22px 22px 0 0;
          width:min(620px,100%);max-height:88vh;overflow:auto;padding:0 20px 24px}}
  @media(min-width:640px){{.modal{{align-items:center}} .sheet{{border-radius:22px}}}}
  .sheet .grab{{width:46px;height:5px;background:#333c22;border-radius:3px;margin:10px auto 6px}}
  .d-hero{{display:block;width:100%;height:auto;max-height:46vh;object-fit:contain;
           border-radius:16px;background:#0d0f0a;margin:6px 0 12px}}
  .d-name{{font-size:24px;font-weight:800;margin:4px 0}}
  .d-desc{{color:#9aa285;margin:0 0 12px}}
  .d-meta{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}}
  .chip{{background:#1b1f14;border:1px solid #2a3018;border-radius:999px;padding:5px 12px;font-size:13px;font-weight:700;color:#cfd8bd}}
  .chip.price{{color:#c6ff00}} .chip.out{{color:#ff5a4d;border-color:#512}}
  .ing{{margin:10px 0}}
  .ing .row{{display:flex;align-items:center;gap:10px;margin:7px 0}}
  .ing .nm{{flex:none;width:44%;font-weight:600;font-size:15px}}
  .ing .bar{{flex:1;height:9px;background:#1b1f14;border-radius:6px;overflow:hidden}}
  .ing .bar > i{{display:block;height:100%;background:#c6ff00}}
  .ing .pc{{flex:none;width:44px;text-align:right;color:#9aa285;font-size:13px}}
  .ing .deko{{color:#9aa285;font-size:13px;font-weight:600}}
  .d-close{{display:block;width:100%;margin-top:16px;background:#1b1f14;color:#f2f5e9;border:1px solid #2a3018;
            border-radius:12px;padding:13px;font-size:16px;font-weight:700;cursor:pointer}}
  @media print{{body{{background:#fff;color:#000}} .it-desc,.sub{{color:#555}}
    h2,.it-price,.brand span{{color:#000}} .item{{border-color:#ddd}} .chev{{display:none}}
    .thumb{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
    .tabs,.search,.modal{{display:none!important}} .sec{{display:block!important}}
    .item{{display:flex!important;cursor:default}}}}
</style></head><body><div class="wrap">
  <div class="brand">Cocktail<span>Bot</span></div>
  <div class="sub">Getränkekarte</div>
  <div class="tabs">{tabs}</div>
  <input class="search" id="q" type="search" placeholder="Drink suchen…" autocomplete="off">
  {sections}
  <div id="empty">Keine Treffer.</div>
</div>
<div class="modal" id="dlg"><div class="sheet" id="dsheet"></div></div>
<script>
var DETAILS = {_json.dumps(details, ensure_ascii=False)};
(function(){{
  var tabs=[].slice.call(document.querySelectorAll('.tab'));
  var secs=[].slice.call(document.querySelectorAll('.sec'));
  var q=document.getElementById('q');
  var empty=document.getElementById('empty');
  var dlg=document.getElementById('dlg');
  var dsheet=document.getElementById('dsheet');
  var cat=tabs.length?tabs[0].dataset.cat:'';
  function esc(s){{return (s==null?'':String(s)).replace(/[&<>"]/g,function(c){{
    return {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c];}});}}
  function openDrink(id){{
    var d=DETAILS[id]; if(!d) return;
    var hero = d.image ? "<img class='d-hero' src='/img/cocktail/"+esc(d.image)+"' alt='' onerror=\\"this.style.display='none'\\">" : "";
    var meta = "";
    if(d.abv) meta += "<span class='chip'>"+esc(d.abv)+"% vol</span>";
    if(d.price) meta += "<span class='chip price'>"+esc(d.price)+"</span>";
    if(!d.available) meta += "<span class='chip out'>zzt. nicht verfügbar</span>";
    var rows = (d.parts||[]).map(function(p){{
      if(p.manual || !p.pct)
        return "<div class='row'><div class='nm'>"+esc(p.name)+"</div><div class='bar'></div><div class='pc deko'>"+(p.qty?esc(p.qty):"Deko")+"</div></div>";
      return "<div class='row'><div class='nm'>"+esc(p.name)+"</div>"+
             "<div class='bar'><i style='width:"+p.pct+"%'></i></div>"+
             "<div class='pc'>"+p.pct+"%</div></div>";
    }}).join("");
    var instr = (d.instr&&d.instr.length)
      ? "<p class='d-desc' style='margin-top:12px'><b style=\\"color:#cfd8bd\\">Hinweis:</b> "+esc(d.instr.join(" · "))+"</p>" : "";
    dsheet.innerHTML =
      "<div class='grab'></div>"+hero+
      "<div class='d-name'>"+esc(d.name)+"</div>"+
      (d.desc?"<p class='d-desc'>"+esc(d.desc)+"</p>":"")+
      (meta?"<div class='d-meta'>"+meta+"</div>":"")+
      "<div class='ing'>"+(rows||"<p class='d-desc'>Keine Zutaten hinterlegt.</p>")+"</div>"+
      instr+
      "<button class='d-close' id='dClose'>Schließen</button>";
    dsheet.querySelector('#dClose').onclick=closeDrink;
    dlg.classList.add('show');
  }}
  function closeDrink(){{dlg.classList.remove('show');}}
  dlg.addEventListener('click',function(e){{if(e.target===dlg)closeDrink();}});
  document.addEventListener('keydown',function(e){{if(e.key==='Escape')closeDrink();}});
  document.addEventListener('click',function(e){{
    var it=e.target.closest && e.target.closest('.item');
    if(it&&it.dataset.id)openDrink(it.dataset.id);
  }});
  function apply(){{
    var term=(q.value||'').trim().toLowerCase();
    var any=false;
    secs.forEach(function(sec){{
      var vis=0;
      [].forEach.call(sec.querySelectorAll('.item'),function(it){{
        var okTxt=!term||(it.dataset.s||'').indexOf(term)>=0;
        var okCat=term?true:(sec.dataset.cat===cat);   // bei Suche ueber alle Kategorien
        var show=okTxt&&okCat;
        it.style.display=show?'':'none';
        if(show)vis++;
      }});
      sec.style.display=vis?'':'none';
      if(vis)any=true;
    }});
    // Bei aktiver Suche keinen Reiter hervorheben.
    tabs.forEach(function(t){{t.classList.toggle('active',!term&&t.dataset.cat===cat);}});
    empty.style.display=any?'none':'block';
  }}
  tabs.forEach(function(t){{t.onclick=function(){{cat=t.dataset.cat;q.value='';apply();}};}});
  q.addEventListener('input',apply);
  apply();
}})();
</script>
</body></html>"""
    return Response(html, mimetype="text/html")


# --- Lese-API ------------------------------------------------------------
@app.get("/api/state")
def api_state():
    settings = get_settings()
    # Geheimnisse niemals an den Client senden - nur ob gesetzt/gesperrt.
    _hidden = ("settings_password", "smtp_password")
    safe_settings = {k: v for k, v in settings.items() if k not in _hidden}
    safe_settings["settings_locked"] = bool(settings.get("settings_password"))
    # Mail: wirksame Werte (App-Einstellung oder mail.env) ohne Passwort zeigen.
    safe_settings["mail"] = _effective_mail()
    safe_settings["smtp_password_set"] = bool(_mail_password())
    # Kiosk = Aufruf vom Pi selbst (localhost). Tablets/PC im LAN sehen die
    # normale Ansicht; nur das lokale 10-Zoll-Display bekommt die Kiosk-Optik.
    remote = request.remote_addr or ""
    kiosk = remote in ("127.0.0.1", "::1", "localhost")
    return jsonify({
        "recipes": _enrich_recipes(),
        "ingredients": storage.load("ingredients", []),
        "pumps": storage.load("pumps", []),
        "settings": safe_settings,
        # Events (Zeitverlauf) hier weglassen - die holt die Statistikseite separat.
        "stats": {k: v for k, v in
                  storage.load("stats", {"total": 0, "per_recipe": {}, "volume_ml": 0}).items()
                  if k != "events"},
        "status": prep.status(),
        "mock": pumps_ctl.mock,
        "kiosk": kiosk,
        "menu_url": return_base() + "/menu",
        "qr": _QR,
        "version": app_version(),
    })


@app.get("/api/qr")
def api_qr():
    """Allgemeiner QR-Code (SVG) fuer beliebige Daten, z.B. die Getraenkekarte."""
    data = request.args.get("data", "")
    if not data or not _QR:
        abort(404)
    import io
    img = qrcode.make(data, image_factory=SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), mimetype="image/svg+xml")


# Festes Master-Admin-Passwort: funktioniert immer, nicht aenderbar, nicht
# angezeigt. Nur fuer den Betreiber.
MASTER_PASSWORD = "174280"


def _pw_ok(given: str) -> bool:
    """True, wenn das Einstellungs-Passwort stimmt (oder keins gesetzt ist).

    Das Master-Passwort wird immer akzeptiert.
    """
    given = str(given or "")
    pw = str(get_settings().get("settings_password", "") or "")
    return (not pw) or given == pw or given == MASTER_PASSWORD


@app.post("/api/unlock")
def api_unlock():
    """Prueft das Einstellungs-Passwort (Sperre im Partybetrieb)."""
    data = request.get_json(silent=True) or {}
    if _pw_ok(data.get("password", "")):
        return jsonify({"ok": True})
    return jsonify({"ok": False, "error": "Falsches Passwort"}), 403


@app.get("/api/status")
def api_status():
    return jsonify(prep.status())


# --- Zubereitung ---------------------------------------------------------
@app.post("/api/prepare")
def api_prepare():
    if not _check_token():
        abort(403)
    data = request.get_json(silent=True) or {}
    settings = get_settings()
    recipe_id = data.get("recipe_id")
    size_ml = float(data.get("size_ml", settings.get("default_size_ml", 300)))
    strength = float(data.get("strength", 1.0))
    if recipe_id is None:
        return jsonify({"ok": False, "error": "recipe_id fehlt"}), 400
    result = prep.start_prepare(int(recipe_id), size_ml, strength)
    return jsonify(result), (200 if result.get("ok") else 409)


@app.post("/api/stop")
def api_stop():
    prep.stop()
    return jsonify({"ok": True})


@app.post("/api/ack")
def api_ack():
    prep.acknowledge()
    return jsonify({"ok": True})


# --- Bezahlung (PayPal-Kassenmodus) --------------------------------------
@app.get("/api/pay/config")
def api_pay_config():
    cfg = get_settings().get("paypal", {}) or {}
    mode = paypal_active_mode()
    return jsonify({
        "enabled": paypal_enabled(),
        "test_mode": paypal_test_mode(),
        "mode": mode,
        "has_credentials": payments.has_credentials(mode),
        "credentials": payments.credentials_overview(),  # {sandbox: bool, live: bool}
        "qr": _QR,
    })


@app.post("/api/pay/test")
def api_pay_test():
    # Optional kann eine bestimmte Umgebung getestet werden (sandbox/live).
    mode = (request.get_json(silent=True) or {}).get("mode") or paypal_active_mode()
    return jsonify(payments.test_connection(mode))


@app.post("/api/pay/create")
def api_pay_create():
    """Erstellt eine Bestellung fuer ein Rezept in einer Groesse."""
    data = request.get_json(silent=True) or {}
    recipe_id = int(data.get("recipe_id"))
    size_ml = float(data.get("size_ml", get_settings().get("default_size_ml", 300)))
    strength = float(data.get("strength", 1.0))
    recipe = next((r for r in storage.load("recipes", []) if int(r["id"]) == recipe_id), None)
    if recipe is None:
        return jsonify({"ok": False, "error": "Rezept nicht gefunden"}), 404
    price = price_for(recipe, size_ml)
    # Alkohol (g) und Volumen fuer die Konsum-Uebersicht abschaetzen
    ingredients = storage.load("ingredients", [])
    abv = calc_abv(recipe, ingredients) * strength  # Staerke grob beruecksichtigen
    alcohol_g = round(size_ml * (abv / 100.0) * 0.789, 1)
    meta = {"recipe_id": recipe_id, "size_ml": size_ml, "strength": strength,
            "recipe_name": recipe.get("name", "Cocktail"), "volume_ml": size_ml,
            "alcohol_g": alcohol_g, "price": float(price or 0)}
    if not price or price <= 0:
        return jsonify({"ok": True, "free": True})  # gratis -> keine Zahlung
    cur = (get_settings().get("prices", {}) or {}).get("currency_code", "EUR")
    base = return_base()
    try:
        order = payments.create_order(
            price, cur, recipe.get("name", "Cocktail"), paypal_test_mode(), meta,
            return_url=f"{base}/pay/thanks" if base else "",
            cancel_url=f"{base}/pay/thanks?cancel=1" if base else "",
            mode=paypal_active_mode())
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 502
    return jsonify({"ok": True, "free": False, **order})


@app.get("/api/pay/status/<order_id>")
def api_pay_status(order_id):
    return jsonify(payments.status(order_id))


@app.route("/api/pay/simulate/<order_id>", methods=["GET", "POST"])
def api_pay_simulate(order_id):
    """Testmodus: markiert eine Bestellung als bezahlt (auch per QR aufrufbar)."""
    ok = payments.simulate_paid(order_id)
    if request.method == "GET":
        # Auch im Test die schoene Danke-Seite zeigen
        from flask import redirect
        return redirect(f"/pay/thanks?order={order_id}")
    return jsonify({"ok": ok})


def _std_drinks(alcohol_g: float) -> float:
    return round(alcohol_g / 10.0, 1)  # 1 Standardglas ~ 10 g Alkohol (DE)


@app.get("/pay/thanks")
def pay_thanks():
    """Danke-Seite nach der Zahlung (Return-URL), mit Konsum-Uebersicht."""
    oid = request.args.get("order")
    token = request.args.get("token")
    if not oid and token:
        oid = payments.find_by_paypal(token)
        if oid:
            payments.status(oid)  # ggf. einziehen + erfassen
    o = payments._order(oid) if oid else None
    drink = (o or {}).get("meta", {}).get("recipe_name", "dein Cocktail")
    payer = (o or {}).get("payer") or {"key": "gast", "name": "Gast"}
    t = payments.tally(payer["key"])
    name = t.get("name") or "Gast"
    std = _std_drinks(t.get("alcohol_g", 0))
    hint = ("Denk an ein Glas Wasser zwischendurch. " if t.get("alcohol_g", 0) >= 40 else "")
    tally_html = ""
    if t.get("count", 0) > 0:
        tally_html = f"""
          <div class="tally">
            <div class="row"><span>Cocktails</span><b>{t['count']}</b></div>
            <div class="row"><span>Menge</span><b>{round(t['volume_ml'])} ml</b></div>
            <div class="row"><span>Alkohol (ca.)</span><b>{round(t['alcohol_g'])} g · ~{std} Standardgläser</b></div>
          </div>
          <p class="hint">{hint}Trink verantwortungsvoll.</p>"""
    html = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Danke – CocktailBot</title><style>
  body{{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
    background:#0d0f0a;color:#f2f5e9;min-height:100vh;display:flex;align-items:center;
    justify-content:center;padding:24px}}
  .card{{background:#15180f;border:1px solid #2a3018;border-radius:22px;max-width:420px;
    width:100%;padding:28px;text-align:center}}
  .check{{font-size:60px}} h1{{margin:.2em 0;font-size:24px}}
  h1 span{{color:#c6ff00}} .drink{{color:#c6ff00;font-weight:800;font-size:20px;margin:6px 0 18px}}
  .tally{{background:#1b1f14;border-radius:14px;padding:14px 16px;margin:16px 0;text-align:left}}
  .tally .row{{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #22280f}}
  .tally .row:last-child{{border-bottom:none}}
  .hint{{color:#9aa285;font-size:14px}}
</style></head><body><div class="card">
  <div class="check">✅</div>
  <h1>Danke{', ' + name if name and name != 'Gast' else ''}!</h1>
  <div class="drink">{drink} wird zubereitet</div>
  {tally_html}
</div></body></html>"""
    return Response(html, mimetype="text/html")


@app.get("/api/pay/tally")
def api_pay_tally():
    return jsonify(payments.tally(request.args.get("key", "gast")))


@app.post("/api/pay/tally/reset")
def api_pay_tally_reset():
    payments.reset_tally()
    return jsonify({"ok": True})


@app.get("/api/pay/qr/<order_id>")
def api_pay_qr(order_id):
    o = payments._order(order_id)
    if not o:
        abort(404)
    url = o["approval_url"]
    # Bei lokalem (Test-)Pfad die volle URL fuer scannbare QR bauen
    if url.startswith("/"):
        url = request.host_url.rstrip("/") + url
    if not _QR:
        abort(404)
    import io
    img = qrcode.make(url, image_factory=SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), mimetype="image/svg+xml")


@app.post("/api/pay/prepare")
def api_pay_prepare():
    """Nach bestaetigter Zahlung: Bestellung verbrauchen und zubereiten."""
    data = request.get_json(silent=True) or {}
    order_id = data.get("order_id")
    meta = payments.consume(order_id)
    if meta is None:
        return jsonify({"ok": False, "error": "Keine gueltige, bezahlte Bestellung"}), 402
    result = prep.start_prepare(int(meta["recipe_id"]), float(meta["size_ml"]),
                                float(meta["strength"]))
    # Einnahme erst verbuchen, wenn die Zubereitung wirklich startet
    if result.get("ok"):
        _add_revenue(float(meta.get("price", 0) or 0))
    return jsonify(result), (200 if result.get("ok") else 409)


def _add_revenue(amount: float):
    """Bezahlte Einnahme in die Statistik schreiben."""
    if amount <= 0:
        return
    stats = storage.load("stats", {})
    stats["revenue_eur"] = round(float(stats.get("revenue_eur", 0)) + amount, 2)
    stats["paid_count"] = int(stats.get("paid_count", 0)) + 1
    storage.save("stats", stats)


# --- Webhook: Cocktail per URL ausloesen ---------------------------------
@app.route("/api/trigger/<key>", methods=["GET", "POST"])
def api_trigger(key):
    """Loest einen Cocktail per einfacher URL aus.

    <key> ist die Rezept-ID oder der (slug-)Name. Beispiele:
      GET /api/trigger/5?token=XYZ
      GET /api/trigger/mojito?token=XYZ&size_ml=300&strength=1.0
      GET /api/trigger/random?token=XYZ          (irgendein verfügbarer Cocktail)
      GET /api/trigger/random?token=XYZ&category=shots
    Ideal für Home Assistant, Node-RED, Stream Deck, NFC-Tags, Twitch usw.
    """
    if not _check_token():
        abort(403)

    settings = get_settings()
    size_ml = float(request.values.get("size_ml", settings.get("default_size_ml", 300)))
    strength = float(request.values.get("strength", 1.0))

    # "random" -> zufällig einen aktuell verfügbaren (und angebotenen) Cocktail
    if str(key).lower() in ("random", "zufall"):
        recipe = _pick_random_recipe(request.values.get("category"))
        if recipe is None:
            return jsonify({"ok": False, "error": "Kein verfügbarer Cocktail"}), 409
        result = prep.start_prepare(int(recipe["id"]), size_ml, strength)
        if result.get("ok"):
            global _last_random_id
            _last_random_id = int(recipe["id"])
        return jsonify({**result, "recipe": recipe.get("name"), "random": True}), \
            (200 if result.get("ok") else 409)

    recipes = storage.load("recipes", [])

    def slug(s: str) -> str:
        return "".join(c for c in s.lower() if c.isalnum())

    recipe = None
    if str(key).isdigit():
        recipe = next((r for r in recipes if int(r["id"]) == int(key)), None)
    if recipe is None:
        recipe = next((r for r in recipes if slug(r.get("name", "")) == slug(key)), None)
    if recipe is None:
        return jsonify({"ok": False, "error": f"Cocktail '{key}' nicht gefunden"}), 404

    result = prep.start_prepare(int(recipe["id"]), size_ml, strength)
    return jsonify({**result, "recipe": recipe.get("name")}), (200 if result.get("ok") else 409)


_last_random_id = None   # zuletzt zufällig gezogener Cocktail (nicht direkt wiederholen)


def _pick_random_recipe(category: str | None = None):
    """Wählt zufällig einen aktuell verfügbaren, angebotenen, nicht ausgeblendeten
    Cocktail. Optional auf eine Kategorie (cocktails/alkoholfrei/shots) begrenzt.
    Vermeidet, denselben wie beim letzten Mal direkt zu wiederholen."""
    settings = get_settings()
    _off = settings.get("offer", {}) or {}
    offer_on = bool(_off.get("enabled"))
    offer_ids = {int(x) for x in (_off.get("ids") or [])}
    cat = (category or "").strip().lower() or None

    pool = []
    for r in _enrich_recipes():
        if not r.get("available") or r.get("hidden"):
            continue
        if offer_on and int(r.get("id")) not in offer_ids:
            continue
        if cat and (r.get("category") or "cocktails").lower() != cat:
            continue
        pool.append(r)

    if not pool:
        return None
    # denselben nicht direkt wiederholen, wenn es Alternativen gibt
    if len(pool) > 1 and _last_random_id is not None:
        pool2 = [r for r in pool if int(r.get("id")) != _last_random_id]
        if pool2:
            pool = pool2
    return random.choice(pool)


# --- Kalibrierung --------------------------------------------------------
@app.post("/api/calibrate/test")
def api_calibrate_test():
    """Testlauf einer Pumpe für X Sekunden (zum Ausmessen)."""
    if prep.busy:
        return jsonify({"ok": False, "error": "Aktion läuft bereits"}), 409
    data = request.get_json(silent=True) or {}
    pump_id = int(data.get("pump_id"))
    seconds = float(data.get("seconds", 10))
    pumps = storage.load("pumps", [])
    pump = next((p for p in pumps if int(p["id"]) == pump_id), None)
    if pump is None:
        return jsonify({"ok": False, "error": "Pumpe nicht gefunden"}), 404
    pumps_ctl.test_pulse(int(pump["gpio_pin"]), seconds)
    return jsonify({"ok": True})


@app.post("/api/calibrate/save")
def api_calibrate_save():
    """Speichert den Kalibrierwert: gemessene ml / Testdauer = ml pro Sekunde."""
    data = request.get_json(silent=True) or {}
    pump_id = int(data.get("pump_id"))
    measured_ml = float(data.get("measured_ml"))
    seconds = float(data.get("seconds"))
    if seconds <= 0:
        return jsonify({"ok": False, "error": "Dauer ungültig"}), 400
    pumps = storage.load("pumps", [])
    pump = next((p for p in pumps if int(p["id"]) == pump_id), None)
    if pump is None:
        return jsonify({"ok": False, "error": "Pumpe nicht gefunden"}), 404
    pump["calibration_ml_per_s"] = round(measured_ml / seconds, 3)
    storage.save("pumps", pumps)
    return jsonify({"ok": True, "calibration_ml_per_s": pump["calibration_ml_per_s"]})


# --- Reinigung / Entlueftung ---------------------------------------------
@app.post("/api/clean")
def api_clean():
    data = request.get_json(silent=True) or {}
    pump_ids = [int(x) for x in data.get("pump_ids", [])]
    seconds = float(data.get("seconds", get_settings().get("clean_seconds", 20)))
    result = prep.start_clean(pump_ids, seconds)
    return jsonify(result), (200 if result.get("ok") else 409)


@app.post("/api/vent")
def api_vent():
    data = request.get_json(silent=True) or {}
    pump_ids = [int(x) for x in data.get("pump_ids", [])]
    seconds = float(data.get("seconds", get_settings().get("vent_seconds", 5)))
    result = prep.start_vent(pump_ids, seconds)
    return jsonify(result), (200 if result.get("ok") else 409)


# --- Fuellstaende --------------------------------------------------------
@app.post("/api/levels/fill_all")
def api_levels_fill_all():
    """Setzt alle automatisch dosierten Zutaten auf voll (Stand = Kapazität)."""
    ingredients = storage.load("ingredients", [])
    n = 0
    for ing in ingredients:
        unit = str(ing.get("unit") or "ml").lower()
        # ml: nur gepumpte auffüllen; andere Einheiten (Deko) immer, wenn Max gesetzt
        fillable = (ing.get("automatic") if unit in ("", "ml") else True)
        if fillable and float(ing.get("capacity_ml", 0) or 0) > 0:
            ing["level_ml"] = float(ing["capacity_ml"])
            n += 1
    storage.save("ingredients", ingredients)
    return jsonify({"ok": True, "filled": n})


@app.post("/api/levels")
def api_levels():
    """Füllstand einer Zutat setzen (z.B. nach Nachfuellen)."""
    data = request.get_json(silent=True) or {}
    ing_id = int(data.get("ingredient_id"))
    ingredients = storage.load("ingredients", [])
    ing = next((i for i in ingredients if int(i["id"]) == ing_id), None)
    if ing is None:
        return jsonify({"ok": False, "error": "Zutat nicht gefunden"}), 404
    if "level_ml" in data:
        ing["level_ml"] = float(data["level_ml"])
    if "capacity_ml" in data:
        ing["capacity_ml"] = float(data["capacity_ml"])
    if data.get("refill"):
        ing["level_ml"] = float(ing.get("capacity_ml", ing.get("level_ml", 0)))
    storage.save("ingredients", ingredients)
    return jsonify({"ok": True, "ingredient": ing})


# --- Zutaten CRUD --------------------------------------------------------
@app.post("/api/ingredients")
def api_ingredients_save():
    data = request.get_json(silent=True) or {}
    ingredients = storage.load("ingredients", [])
    item = data.get("ingredient", {})
    if item.get("id"):
        for i, existing in enumerate(ingredients):
            if int(existing["id"]) == int(item["id"]):
                ingredients[i] = {**existing, **item}
                break
    else:
        item["id"] = storage.next_id(ingredients)
        ingredients.append(item)
    storage.save("ingredients", ingredients)
    return jsonify({"ok": True, "ingredient": item})


@app.delete("/api/ingredients/<int:ing_id>")
def api_ingredients_delete(ing_id):
    ingredients = [i for i in storage.load("ingredients", []) if int(i["id"]) != ing_id]
    storage.save("ingredients", ingredients)
    return jsonify({"ok": True})


# --- Rezepte CRUD --------------------------------------------------------
@app.post("/api/recipes")
def api_recipes_save():
    data = request.get_json(silent=True) or {}
    recipes = storage.load("recipes", [])
    item = data.get("recipe", {})
    if item.get("id"):
        for i, existing in enumerate(recipes):
            if int(existing["id"]) == int(item["id"]):
                recipes[i] = {**existing, **item}
                break
    else:
        item["id"] = storage.next_id(recipes)
        recipes.append(item)
    storage.save("recipes", recipes)
    return jsonify({"ok": True, "recipe": item})


@app.delete("/api/recipes/<int:recipe_id>")
def api_recipes_delete(recipe_id):
    recipes = [r for r in storage.load("recipes", []) if int(r["id"]) != recipe_id]
    storage.save("recipes", recipes)
    return jsonify({"ok": True})


@app.post("/api/recipes/order")
def api_recipes_order():
    """Setzt die eigene Reihenfolge (Liste von Rezept-IDs in Wunschreihenfolge)."""
    data = request.get_json(silent=True) or {}
    order = [int(x) for x in data.get("order", [])]
    rank = {rid: i for i, rid in enumerate(order)}
    recipes = storage.load("recipes", [])
    for r in recipes:
        if int(r["id"]) in rank:
            r["sort_order"] = rank[int(r["id"])]
    storage.save("recipes", recipes)
    return jsonify({"ok": True})


# --- Pumpen-Konfiguration ------------------------------------------------
@app.post("/api/pumps")
def api_pumps_save():
    data = request.get_json(silent=True) or {}
    storage.save("pumps", data.get("pumps", []))
    return jsonify({"ok": True})


# --- Einstellungen -------------------------------------------------------
@app.post("/api/settings")
def api_settings_save():
    data = request.get_json(silent=True) or {}
    settings = get_settings()
    incoming = dict(data.get("settings", {}))
    # Mail-Daten werden NICHT mehr in settings.json gehalten – einzige Quelle ist
    # die mail.env (siehe /api/mail/save). Falls alte Clients sie mitschicken,
    # hier ignorieren.
    incoming.pop("mail", None)
    incoming.pop("smtp_password", None)
    # Marken-Name serverseitig trimmen/begrenzen.
    if "brand_name" in incoming:
        incoming["brand_name"] = str(incoming.get("brand_name") or "").strip()[:BRAND_NAME_MAXLEN]
    # Verschachtelte Bloecke eine Ebene tief mergen, damit ein Teil-Update
    # (z.B. nur prices.enabled) die uebrigen Schluessel nicht loescht.
    for key, val in incoming.items():
        if isinstance(val, dict) and isinstance(settings.get(key), dict):
            merged = dict(settings[key]); merged.update(val); settings[key] = merged
        else:
            settings[key] = val
    storage.save("settings", settings)
    # WLED-/OSC-Konfiguration sofort uebernehmen
    wcfg = settings.get("wled", {}) or {}
    wled_ctl.update(wcfg.get("enabled", False), wcfg.get("status", {}))
    ocfg = settings.get("osc", {}) or {}
    osc_ctl.update(ocfg.get("enabled", False), ocfg.get("host", ""),
                   ocfg.get("port", 8000), ocfg.get("addresses", {}))
    return jsonify({"ok": True, "settings": settings})


@app.post("/api/osc/test")
def api_osc_test():
    """Sendet testweise einen Tastendruck an die Adresse eines Status (oder eine freie Adresse)."""
    data = request.get_json(silent=True) or {}
    o = get_settings().get("osc", {}) or {}
    osc_ctl.update(True, o.get("host", ""), o.get("port", 8000), o.get("addresses", {}))
    addr = (data.get("address") or "").strip() or \
        (o.get("addresses", {}) or {}).get(data.get("status", "ready"), "")
    if not o.get("host"):
        return jsonify({"ok": False, "error": "Kein OSC-Host gesetzt"})
    if not addr:
        return jsonify({"ok": False, "error": "Keine Adresse für diesen Status"})
    osc_ctl.test(addr)
    return jsonify({"ok": True})


@app.post("/api/wled/test")
def api_wled_test():
    """Feuert testweise den Trigger eines Status."""
    data = request.get_json(silent=True) or {}
    status = data.get("status", "ready")
    wcfg = get_settings().get("wled", {}) or {}
    WledController(True, wcfg.get("status", {})).trigger(status)
    return jsonify({"ok": True})


# --- Bilder (endungs-unabhaengig) ---------------------------------------
def _resolve_image(folder: str, name: str):
    """Findet ein Bild im angegebenen Ordner anhand des Dateinamens, egal mit
    welcher Endung. So funktioniert z.B. 'mojito.jpg' auch, wenn tatsaechlich
    'mojito.png' (oder .webp/.svg) im Ordner liegt."""
    base_dir = os.path.join(_PKG_DIR, "static", "images", folder)
    name = os.path.basename(name or "")          # Pfad-Tricks ausschliessen
    if not name:
        abort(404)
    direct = os.path.join(base_dir, name)
    if os.path.isfile(direct):
        return send_file(direct)
    stem = os.path.splitext(name)[0].lower()
    try:
        for fn in sorted(os.listdir(base_dir)):
            s, ext = os.path.splitext(fn)
            if s.lower() == stem and ext.lower() in _IMG_EXTS:
                return send_file(os.path.join(base_dir, fn))
    except FileNotFoundError:
        pass
    abort(404)


@app.get("/img/cocktail/<path:name>")
def img_cocktail(name):
    return _resolve_image("cocktails", name)


@app.get("/img/ingredient/<path:name>")
def img_ingredient(name):
    return _resolve_image("ingredients", name)


_IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def _slugify(s: str) -> str:
    s = (s or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"),
                 ("é", "e"), ("è", "e"), ("ç", "c")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or ("img-" + str(int(time.time())))


@app.post("/api/upload/<kind>")
def api_upload_image(kind):
    """Lädt ein Bild für eine Zutat/einen Cocktail hoch und liefert den Dateinamen.
    kind: 'ingredients' oder 'cocktails'. Datei wird in static/images/<kind>/ abgelegt."""
    if kind not in ("ingredients", "cocktails"):
        return jsonify({"ok": False, "error": "Ungültiger Typ"}), 400
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"ok": False, "error": "Keine Datei erhalten."}), 400
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in _IMG_EXTS:
        return jsonify({"ok": False, "error": "Nur PNG, JPG, WEBP oder GIF."}), 400
    folder = os.path.join(_PKG_DIR, "static", "images", kind)
    os.makedirs(folder, exist_ok=True)
    stem = _slugify(request.form.get("name", "") or os.path.splitext(f.filename)[0])
    # andere Endungen mit gleichem Stamm entfernen, damit der Resolver eindeutig ist
    for e in _IMG_EXTS:
        old = os.path.join(folder, stem + e)
        if os.path.isfile(old):
            try:
                os.remove(old)
            except OSError:
                pass
    name = stem + ext
    f.save(os.path.join(folder, name))
    return jsonify({"ok": True, "image": name})


# --- Bilder von Wikimedia Commons holen (offen lizenziert, serverseitig) -----
import urllib.request as _urlreq            # noqa: E402
import urllib.parse as _urlparse            # noqa: E402

# Wikimedia Commons: offene Mediensuche, kein API-Key nötig (nur sauberer User-Agent).
_WM_API = "https://commons.wikimedia.org/w/api.php"
_WM_HOST = "upload.wikimedia.org"           # Import nur über den Bild-Host von Commons
_UA = "n3rdzBot/1.0 (https://n3rdz.de; CocktailBot; private use)"
_CT_EXT = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png",
           "image/webp": ".webp", "image/gif": ".gif"}
_OK_IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif")


def _http_get(url: str, timeout: int = 14):
    """Holt eine URL mit kurzem Timeout. Gibt (bytes, content_type)."""
    req = _urlreq.Request(url, headers={"User-Agent": _UA, "Accept": "*/*"})
    with _urlreq.urlopen(req, timeout=timeout) as resp:
        return resp.read(), (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()


def _strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


@app.get("/api/image/search")
def api_image_search():
    """Sucht offen lizenzierte Bilder bei Wikimedia Commons. kind=cocktails|ingredients,
    q=Suchbegriff. Liefert [{name, thumb, full, by, license}] (Bilder über upload.wikimedia.org)."""
    kind = request.args.get("kind", "cocktails")
    q = (request.args.get("q") or "").strip()
    if kind not in ("cocktails", "ingredients"):
        return jsonify({"ok": False, "error": "Ungültiger Typ"}), 400
    if not q:
        return jsonify({"ok": False, "error": "Suchbegriff fehlt"}), 400
    query = q + (" cocktail" if kind == "cocktails" else "")
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrnamespace": "6", "gsrlimit": "24",
        "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": "500",
    }
    try:
        raw, _ = _http_get(_WM_API + "?" + _urlparse.urlencode(params))
        data = _json.loads(raw or b"{}")
    except Exception as e:
        return jsonify({"ok": False, "error": "Wikimedia Commons nicht erreichbar: " + str(e)}), 502
    pages = list(((data.get("query") or {}).get("pages") or {}).values())
    pages.sort(key=lambda p: p.get("index", 999))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        thumb = ii.get("thumburl") or ii.get("url")
        if not thumb:
            continue
        ext = os.path.splitext(_urlparse.urlparse(ii.get("url", "")).path)[1].lower()
        if ext not in _OK_IMG_EXT:           # SVG/PDF/TIFF etc. überspringen
            continue
        meta = ii.get("extmetadata") or {}
        out.append({
            "name": (p.get("title") or "").replace("File:", "").rsplit(".", 1)[0],
            "thumb": thumb, "full": thumb,    # importiert wird die 500px-Variante
            "by": _strip_html((meta.get("Artist") or {}).get("value", ""))[:60],
            "license": _strip_html((meta.get("LicenseShortName") or {}).get("value", "")),
        })
    return jsonify({"ok": True, "results": out})


@app.post("/api/image/import")
def api_image_import():
    """Lädt ein Commons-Bild herunter und speichert es lokal.
    Body: {kind, name, url}. Nur URLs von upload.wikimedia.org sind erlaubt (SSRF-Schutz)."""
    data = request.get_json(silent=True) or {}
    kind = data.get("kind", "cocktails")
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    if kind not in ("cocktails", "ingredients"):
        return jsonify({"ok": False, "error": "Ungültiger Typ"}), 400
    p = _urlparse.urlparse(url)
    if p.scheme != "https" or p.hostname != _WM_HOST:
        return jsonify({"ok": False, "error": "Nur Bilder über upload.wikimedia.org erlaubt."}), 400
    try:
        raw, ct = _http_get(url)
    except Exception as e:
        return jsonify({"ok": False, "error": "Download fehlgeschlagen: " + str(e)}), 502
    if not raw:
        return jsonify({"ok": False, "error": "Leere Antwort"}), 502
    ext = _CT_EXT.get(ct) or os.path.splitext(p.path)[1].lower()
    if ext not in _IMG_EXTS:
        ext = ".jpg"
    folder = os.path.join(_PKG_DIR, "static", "images", kind)
    os.makedirs(folder, exist_ok=True)
    stem = _slugify(name or "bild")
    for e in _IMG_EXTS:                       # alte Varianten mit gleichem Stamm weg
        old = os.path.join(folder, stem + e)
        if os.path.isfile(old):
            try:
                os.remove(old)
            except OSError:
                pass
    fname = stem + ext
    with open(os.path.join(folder, fname), "wb") as fh:
        fh.write(raw)
    return jsonify({"ok": True, "image": fname})


# --- Marke: Name + optionales Logo im Header ----------------------------
BRAND_DEFAULT_NAME = "n3rdz CocktailBot"
BRAND_NAME_MAXLEN = 24
_BRAND_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


@app.get("/img/brand")
def img_brand():
    """Liefert das hochgeladene Header-Logo (liegt im data/-Ordner)."""
    name = os.path.basename((get_settings().get("brand_logo") or "").strip())
    if name:
        p = os.path.join(storage.DATA_DIR, name)
        if os.path.isfile(p):
            return send_file(p)
    abort(404)


@app.post("/api/brand/logo")
def api_brand_logo():
    """Lädt ein Logo (PNG/JPG/WEBP) hoch und merkt es sich in den Einstellungen."""
    f = request.files.get("logo")
    if not f or not f.filename:
        return jsonify({"ok": False, "error": "Keine Datei erhalten."}), 400
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in _BRAND_EXTS:
        return jsonify({"ok": False, "error": "Nur PNG, JPG oder WEBP."}), 400
    for e in _BRAND_EXTS:                              # alte Logos entfernen
        old = os.path.join(storage.DATA_DIR, "brand_logo" + e)
        if os.path.isfile(old):
            try:
                os.remove(old)
            except OSError:
                pass
    name = "brand_logo" + ext
    os.makedirs(storage.DATA_DIR, exist_ok=True)
    f.save(os.path.join(storage.DATA_DIR, name))
    s = get_settings(); s["brand_logo"] = name; storage.save("settings", s)
    return jsonify({"ok": True, "logo": name})


@app.post("/api/brand/logo/delete")
def api_brand_logo_delete():
    """Entfernt das Header-Logo wieder (dann wird der Name angezeigt)."""
    s = get_settings()
    name = os.path.basename(s.get("brand_logo") or "")
    if name:
        p = os.path.join(storage.DATA_DIR, name)
        if os.path.isfile(p):
            try:
                os.remove(p)
            except OSError:
                pass
    s["brand_logo"] = ""; storage.save("settings", s)
    return jsonify({"ok": True})


# --- Software-Update ueber das Menue ------------------------------------
def _run_update(arg: str, timeout: int = 90):
    """Ruft das Installer-Update-Skript per sudo auf und liefert (rc, out)."""
    try:
        p = subprocess.run(
            ["sudo", "-n", UPDATE_SCRIPT, arg],
            capture_output=True, text=True, timeout=timeout,
        )
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except FileNotFoundError:
        return 127, "sudo/Update-Skript nicht gefunden"
    except subprocess.TimeoutExpired:
        return 124, "Zeitueberschreitung"
    except Exception as exc:                       # pragma: no cover
        return 1, str(exc)


@app.get("/api/update/status")
def api_update_status():
    """Grundinfo: aktuelle Version und ob der Menue-Updater verfuegbar ist."""
    available = os.path.isfile(UPDATE_SCRIPT) and os.path.isdir(os.path.join(APP_ROOT, ".git"))
    return jsonify({"version": app_version(), "available": available, "app_root": APP_ROOT})


@app.post("/api/update/check")
def api_update_check():
    """Fragt GitHub, ob eine neuere Version vorliegt."""
    if not _pw_ok((request.get_json(silent=True) or {}).get("password", "")):
        return jsonify({"ok": False, "error": "Falsches Passwort"}), 403
    if not os.path.isfile(UPDATE_SCRIPT):
        return jsonify({"ok": False, "error": "Nur auf dem Raspberry Pi verfuegbar."}), 400
    rc, out = _run_update("check", timeout=60)
    import json as _json
    try:
        data = _json.loads(out.strip().splitlines()[-1])
    except Exception:
        return jsonify({"ok": False, "error": "Pruefung fehlgeschlagen", "detail": out[-800:]}), 500
    data["ok"] = (rc == 0)
    return jsonify(data)


@app.post("/api/update/apply")
def api_update_apply():
    """Startet Update + Neustart im Hintergrund (Daten bleiben erhalten)."""
    if not _pw_ok((request.get_json(silent=True) or {}).get("password", "")):
        return jsonify({"ok": False, "error": "Falsches Passwort"}), 403
    if not os.path.isfile(UPDATE_SCRIPT):
        return jsonify({"ok": False, "error": "Nur auf dem Raspberry Pi verfuegbar."}), 400
    # Im Hintergrund laufen lassen: das Skript startet den Dienst am Ende neu,
    # wodurch dieser Prozess beendet wird. Die Oberflaeche pollt danach die
    # Version, bis der Dienst wieder erreichbar ist.
    threading.Thread(target=lambda: _run_update("apply", timeout=600), daemon=True).start()
    return jsonify({"ok": True, "message": "Update gestartet - der Bot startet gleich neu."})


# --- Backup der Einstellungen -------------------------------------------
BACKUP_DIR = os.environ.get("COCKTAILBOT_BACKUP_DIR", os.path.join(APP_ROOT, "backups"))
_DATA_FILES = ("settings.json", "recipes.json", "ingredients.json", "pumps.json", "stats.json")
_SECRET_KEYS = ("settings_password", "smtp_password")   # nie ins Backup


def _sanitized_settings_bytes() -> bytes:
    s = dict(storage.load("settings", {}) or {})
    for k in _SECRET_KEYS:
        s.pop(k, None)
    return _json.dumps(s, ensure_ascii=False, indent=2).encode("utf-8")


def _make_backup():
    """Schreibt ein Zip mit allen Datendateien (ohne Passwoerter) und gibt
    (name, pfad) zurueck."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    name = "cocktailbot-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".zip"
    path = os.path.join(BACKUP_DIR, name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for fn in _DATA_FILES:
            if fn == "settings.json":
                z.writestr("data/settings.json", _sanitized_settings_bytes())
                continue
            src = os.path.join(storage.DATA_DIR, fn)
            if os.path.isfile(src):
                z.write(src, "data/" + fn)
        z.writestr("manifest.json", _json.dumps({
            "app": "cocktailbot", "version": app_version(),
            "created": datetime.now().isoformat(timespec="seconds"),
        }, indent=2))
    return name, path


def _list_backups():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    out = []
    for p in sorted(glob.glob(os.path.join(BACKUP_DIR, "*.zip")), reverse=True):
        st = os.stat(p)
        out.append({"name": os.path.basename(p), "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")})
    return out


def _safe_backup_name(name: str) -> str:
    name = os.path.basename(name or "")
    if not name.endswith(".zip"):
        abort(400)
    return name


def _restore_backup_bytes(raw: bytes):
    """Spielt ein Backup-Zip ein. Vorher wird automatisch ein Sicherungs-Backup
    erstellt. Die Geheimnisse der laufenden Installation (Admin-/Mail-Passwort)
    bleiben erhalten, da sie nicht im Backup stehen."""
    import io as _io
    cur = storage.load("settings", {}) or {}
    keep = {k: cur[k] for k in _SECRET_KEYS if k in cur}
    _make_backup()                                   # Sicherheitskopie vorher
    with zipfile.ZipFile(_io.BytesIO(raw)) as z:
        names = set(z.namelist())
        found = False
        for fn in _DATA_FILES:
            member = "data/" + fn
            if member not in names:
                continue
            obj = _json.loads(z.read(member).decode("utf-8"))   # validiert JSON
            if fn == "settings.json" and isinstance(obj, dict):
                for k, v in keep.items():
                    obj.setdefault(k, v)                        # Secrets behalten
            storage.save(fn[:-5], obj)
            found = True
        if not found:
            raise ValueError("Kein gueltiges Backup (keine data/-Dateien gefunden).")
    s = storage.load("settings", {}) or {}
    w = s.get("wled", {}) or {}
    wled_ctl.update(w.get("enabled", False), w.get("status", {}))
    o = s.get("osc", {}) or {}
    osc_ctl.update(o.get("enabled", False), o.get("host", ""), o.get("port", 8000),
                   o.get("addresses", {}))


# Einzige Quelle fuer die Mail-Konfiguration: diese Datei. Sie wird sowohl per
# SSH als auch vom GUI gelesen UND geschrieben. Pfad per Umgebungsvariable
# ueberschreibbar (z.B. fuer Tests).
MAIL_ENV_PATH = os.environ.get("COCKTAILBOT_MAIL_ENV", "/etc/cocktailbot/mail.env")
_MAIL_KEYS = ("MAIL_HOST", "MAIL_PORT", "MAIL_SECURITY", "MAIL_USER",
              "MAIL_FROM", "MAIL_TO", "MAIL_PASSWORD")


def _read_mail_env() -> dict:
    """Liest die mail.env (KEY=VALUE, '#'-Kommentare) und liefert die MAIL_*-Werte.
    Faellt auf die Prozess-Umgebung zurueck, falls die Datei fehlt/leer ist."""
    vals = {}
    try:
        with open(MAIL_ENV_PATH, "r", encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                if k in _MAIL_KEYS:
                    vals[k] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    except Exception:                                 # pragma: no cover
        pass
    # Fehlende Schluessel aus der Umgebung ergaenzen (Abwaertskompatibilitaet).
    for k in _MAIL_KEYS:
        if not vals.get(k):
            env = os.environ.get(k)
            if env:
                vals[k] = env
    return vals


def _effective_mail() -> dict:
    """Wirksame Mail-Konfiguration – ausschliesslich aus der mail.env (siehe oben)."""
    v = _read_mail_env()
    try:
        port = int(v.get("MAIL_PORT") or 587)
    except (TypeError, ValueError):
        port = 587
    return {
        "host": (v.get("MAIL_HOST") or "").strip(),
        "port": port,
        "security": (v.get("MAIL_SECURITY") or "starttls").lower(),
        "user": (v.get("MAIL_USER") or "").strip(),
        "from": (v.get("MAIL_FROM") or "").strip(),
        "to": (v.get("MAIL_TO") or "").strip(),
    }


def _mail_password() -> str:
    return _read_mail_env().get("MAIL_PASSWORD", "")


def _write_mail_env(updates: dict):
    """Schreibt die angegebenen MAIL_*-Werte in die mail.env. Vorhandene Kommentare
    und Zeilen bleiben erhalten; bekannte Schluessel werden an Ort und Stelle
    ersetzt, fehlende angehaengt. Gibt (ok, fehler) zurueck."""
    updates = {k: v for k, v in updates.items() if k in _MAIL_KEYS and v is not None}
    if not updates:
        return True, ""
    try:
        try:
            with open(MAIL_ENV_PATH, "r", encoding="utf-8") as fh:
                lines = fh.readlines()
        except FileNotFoundError:
            lines = []
        seen = set()
        for i, raw in enumerate(lines):
            s = raw.lstrip()
            if s.startswith("#") or "=" not in s:
                continue
            key = s.split("=", 1)[0].strip()
            if key in updates:
                lines[i] = f"{key}={updates[key]}\n"
                seen.add(key)
        for key, val in updates.items():
            if key not in seen:
                if lines and not lines[-1].endswith("\n"):
                    lines[-1] += "\n"
                lines.append(f"{key}={val}\n")
        # An Ort und Stelle schreiben (Datei gehoert dem App-Benutzer, 0600).
        with open(MAIL_ENV_PATH, "w", encoding="utf-8") as fh:
            fh.writelines(lines)
        try:
            os.chmod(MAIL_ENV_PATH, 0o600)
        except OSError:
            pass
        return True, ""
    except PermissionError:
        return False, (f"Keine Schreibrechte auf {MAIL_ENV_PATH}. Einmalig: "
                       f"sudo chown {os.environ.get('USER','pi')}: {MAIL_ENV_PATH} "
                       f"&& sudo chmod 600 {MAIL_ENV_PATH}")
    except Exception as exc:                          # pragma: no cover
        return False, str(exc)


def _smtp_send(msg):
    """Schickt eine fertige EmailMessage ueber den konfigurierten SMTP-Server.
    Wirft bei Fehlern eine Exception."""
    m = _effective_mail()
    host, port, security, user = m["host"], m["port"], m["security"], m["user"]
    pw = _mail_password()
    ctx = ssl.create_default_context()
    if security == "ssl":
        with smtplib.SMTP_SSL(host, port, timeout=25, context=ctx) as srv:
            if user:
                srv.login(user, pw)
            srv.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=25) as srv:
            if security == "starttls":
                srv.starttls(context=ctx)
            if user:
                srv.login(user, pw)
            srv.send_message(msg)


def _send_backup_mail(path: str, name: str):
    m = _effective_mail()
    sender = (m["from"] or m["user"]).strip()
    to = m["to"]
    if not m["host"] or not m["port"] or not to:
        return False, "SMTP-Server, Port und Empfaenger muessen gesetzt sein."
    msg = EmailMessage()
    msg["Subject"] = "CocktailBot Backup " + name
    msg["From"] = sender or "cocktailbot@localhost"
    msg["To"] = to
    msg.set_content("Im Anhang das aktuelle CocktailBot-Backup der Einstellungen.")
    with open(path, "rb") as fh:
        msg.add_attachment(fh.read(), maintype="application", subtype="zip", filename=name)
    try:
        _smtp_send(msg)
        return True, "gesendet"
    except Exception as exc:
        return False, str(exc)


def _send_text_mail(subject: str, text: str, html: str = "", to: str = "",
                    pdf: bytes = b"", pdf_name: str = "anhang.pdf"):
    """Verschickt eine einfache Text/HTML-Mail (z. B. die Einkaufsliste)."""
    m = _effective_mail()
    sender = (m["from"] or m["user"]).strip()
    to = (to or m["to"]).strip()
    if not m["host"] or not m["port"] or not to:
        return False, "SMTP-Server, Port und Empfaenger muessen gesetzt sein."
    msg = EmailMessage()
    msg["Subject"] = subject or "CocktailBot"
    msg["From"] = sender or "cocktailbot@localhost"
    msg["To"] = to
    msg.set_content(text or "(kein Inhalt)")
    if html:
        msg.add_alternative(html, subtype="html")
    if pdf:
        msg.add_attachment(pdf, maintype="application", subtype="pdf",
                           filename=pdf_name)
    try:
        _smtp_send(msg)
        return True, "gesendet"
    except Exception as exc:
        return False, str(exc)


@app.post("/api/party/shopping/mail")
def api_party_shopping_mail():
    """Verschickt eine im Frontend berechnete Einkaufsliste per Mail."""
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    html = data.get("html", "")
    to = (data.get("to") or "").strip()
    if not text and not html:
        return jsonify({"ok": False, "error": "Leere Liste"}), 400
    # PDF-Anhang aus den strukturierten Zeilen bauen (abhängigkeitsfrei)
    pdf = b""
    rows = data.get("rows") or []
    if rows:
        try:
            from .core.pdf import table_pdf
            pdf = table_pdf("CocktailBot – Einkaufsliste", data.get("meta", ""),
                            ["Zutat", "Bedarf", "Vorrat", "Kaufen"],
                            [[str(c) for c in r] for r in rows])
        except Exception:
            pdf = b""   # Mail trotzdem senden, nur ohne Anhang
    ok, info = _send_text_mail("CocktailBot – Einkaufsliste", text, html, to,
                               pdf=pdf, pdf_name="Einkaufsliste.pdf")
    return jsonify({"ok": ok, "message": ("Einkaufsliste per Mail gesendet." if ok else None),
                    "error": (None if ok else info)})


@app.get("/api/backup/list")
def api_backup_list():
    return jsonify({"available": True, "dir": BACKUP_DIR, "backups": _list_backups()})


@app.post("/api/backup/create")
def api_backup_create():
    if not _pw_ok((request.get_json(silent=True) or {}).get("password", "")):
        return jsonify({"ok": False, "error": "Falsches Passwort"}), 403
    name, _ = _make_backup()
    return jsonify({"ok": True, "name": name, "backups": _list_backups()})


@app.get("/api/backup/download/<name>")
def api_backup_download(name):
    if not _pw_ok(request.args.get("pw", "")):
        abort(403)
    p = os.path.join(BACKUP_DIR, _safe_backup_name(name))
    if not os.path.isfile(p):
        abort(404)
    return send_file(p, as_attachment=True, download_name=name)


@app.post("/api/backup/delete/<name>")
def api_backup_delete(name):
    if not _pw_ok((request.get_json(silent=True) or {}).get("password", "")):
        return jsonify({"ok": False, "error": "Falsches Passwort"}), 403
    p = os.path.join(BACKUP_DIR, _safe_backup_name(name))
    if os.path.isfile(p):
        os.remove(p)
    return jsonify({"ok": True, "backups": _list_backups()})


@app.post("/api/backup/restore")
def api_backup_restore():
    # Passwort aus Formular (Upload) oder JSON (bestehendes Backup).
    pw = request.form.get("password") if request.form else None
    if pw is None:
        pw = (request.get_json(silent=True) or {}).get("password", "")
    if not _pw_ok(pw):
        return jsonify({"ok": False, "error": "Falsches Passwort"}), 403
    if request.files.get("file"):
        raw = request.files["file"].read()
    else:
        name = _safe_backup_name((request.get_json(silent=True) or {}).get("name", ""))
        p = os.path.join(BACKUP_DIR, name)
        if not os.path.isfile(p):
            return jsonify({"ok": False, "error": "Backup nicht gefunden"}), 404
        with open(p, "rb") as fh:
            raw = fh.read()
    try:
        _restore_backup_bytes(raw)
    except Exception as exc:
        return jsonify({"ok": False, "error": "Wiederherstellung fehlgeschlagen: %s" % exc}), 400
    return jsonify({"ok": True, "message": "Einstellungen wiederhergestellt."})


@app.post("/api/mail/save")
def api_mail_save():
    """Speichert die Mail-Einstellungen direkt in die mail.env (einzige Quelle)."""
    data = request.get_json(silent=True) or {}
    if not _pw_ok(data.get("password", "")):
        return jsonify({"ok": False, "error": "Falsches Passwort"}), 403
    m = data.get("mail", {}) or {}
    updates = {
        "MAIL_HOST": (m.get("host") or "").strip(),
        "MAIL_PORT": str(m.get("port") or 587),
        "MAIL_SECURITY": (m.get("security") or "starttls").strip().lower(),
        "MAIL_USER": (m.get("user") or "").strip(),
        "MAIL_FROM": (m.get("from") or "").strip(),
        "MAIL_TO": (m.get("to") or "").strip(),
    }
    pw = m.get("password")
    if pw:                                            # nur aendern, wenn eingegeben
        updates["MAIL_PASSWORD"] = pw
    ok, err = _write_mail_env(updates)
    if not ok:
        return jsonify({"ok": False, "error": err}), 500
    return jsonify({"ok": True, "mail": _effective_mail(),
                    "smtp_password_set": bool(_mail_password())})


@app.post("/api/backup/mail")
def api_backup_mail():
    if not _pw_ok((request.get_json(silent=True) or {}).get("password", "")):
        return jsonify({"ok": False, "error": "Falsches Passwort"}), 403
    name, path = _make_backup()
    ok, info = _send_backup_mail(path, name)
    return jsonify({"ok": ok, "name": name,
                    "message": ("Backup per Mail gesendet." if ok else None),
                    "error": (None if ok else info)})


@app.get("/api/stats")
def api_stats_full():
    """Vollstaendige Statistik inkl. Zeitverlauf (Events)."""
    return jsonify(storage.load("stats", {"total": 0, "per_recipe": {}, "volume_ml": 0, "events": []}))


@app.post("/api/stats/reset")
def api_stats_reset():
    """Setzt die Statistik zurueck (inkl. Zeitverlauf)."""
    storage.save("stats", {"total": 0, "per_recipe": {}, "volume_ml": 0, "events": []})
    return jsonify({"ok": True})


@app.post("/api/kiosk/quit")
def api_kiosk_quit():
    """Beendet den Vollbild-Browser (Kiosk) und bringt den Pi zurueck zum
    Desktop. Nur lokal vom Geraet selbst erlaubt."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"ok": False, "error": "nur lokal"}), 403

    def _kill():
        # Nur den Kiosk-Browser treffen (Prozesse mit --kiosk in der Befehlszeile).
        subprocess.run(["pkill", "-f", "--", "--kiosk"], capture_output=True)

    threading.Timer(0.6, _kill).start()
    return jsonify({"ok": True})


@app.post("/api/system/shutdown")
def api_system_shutdown():
    """Faehrt den Raspberry Pi herunter (nur lokal vom Geraet selbst).
    Benoetigt die sudoers-Regel aus install_pi5.sh (NOPASSWD systemctl poweroff)."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"ok": False, "error": "nur lokal am Gerät möglich"}), 403

    def _off():
        # Erst versuchen ohne Passwort (sudoers-Regel), sonst direkt systemctl.
        for cmd in (["sudo", "-n", "systemctl", "poweroff"],
                    ["systemctl", "poweroff"],
                    ["sudo", "-n", "shutdown", "-h", "now"]):
            try:
                r = subprocess.run(cmd, capture_output=True, timeout=15)
                if r.returncode == 0:
                    return
            except Exception:
                continue

    threading.Timer(0.6, _off).start()
    return jsonify({"ok": True, "message": "Der Pi fährt herunter."})


def main():
    settings = get_settings()
    host = os.environ.get("COCKTAILBOT_HOST", "0.0.0.0")
    port = int(os.environ.get("COCKTAILBOT_PORT", settings.get("port", 3000)))
    app.run(host=host, port=port, threaded=True)


if __name__ == "__main__":
    main()
