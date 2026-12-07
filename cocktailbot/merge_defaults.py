#!/usr/bin/env python3
"""Additive Zusammenfuehrung der Standard-Daten (Rezepte/Zutaten).

Wird beim Menue-Update aufgerufen. Grundidee:

* "canonical" = frisch aus Git (nach `git reset --hard`) -> der ausgelieferte
  Soll-Stand inkl. evtl. neuer Standard-Rezepte/-Zutaten.
* "live"      = die zuvor gesicherten Nutzerdaten des Pi.

Ergebnis: ALLE Live-Eintraege bleiben UNVERAENDERT erhalten. Zusaetzlich
werden nur solche Standard-Eintraege ergaenzt, die in den Live-Daten noch
gar nicht vorkommen (abgeglichen ueber `id`, ersatzweise ueber den Namen).
Es wird nie ein bestehender Eintrag veraendert oder geloescht -> rein additiv.

Aufruf:
    python3 merge_defaults.py --canonical <dir> --live <dir> --out <dir>

Alle drei Verzeichnisse enthalten (bzw. bekommen) recipes.json und
ingredients.json. Fehlt eine Live-Datei, wird der Canonical-Stand uebernommen;
fehlt der Canonical-Stand, bleiben die Live-Daten unveraendert.
"""
import argparse
import json
import os
import re
import sys

FILES = ("ingredients.json", "recipes.json")   # Zutaten zuerst (Rezepte koennen sie referenzieren)


def _norm(name):
    """Name fuer den Dubletten-Abgleich normalisieren (Klein, nur a-z0-9)."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def _load(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else None
    except FileNotFoundError:
        return None
    except Exception as exc:                       # pragma: no cover
        print(f"[merge] WARN: {path} nicht lesbar: {exc}", file=sys.stderr)
        return None


def _merge_list(canonical, live):
    """Live unveraendert + fehlende Canonical-Eintraege anhaengen."""
    if live is None:
        return list(canonical or []), 0
    if not canonical:
        return list(live), 0

    live_ids = {r.get("id") for r in live if isinstance(r, dict) and r.get("id") is not None}
    live_names = {_norm(r.get("name")) for r in live if isinstance(r, dict)}

    merged = list(live)
    added = []
    max_sort = max(
        [r.get("sort_order", 0) for r in live if isinstance(r, dict)] or [0]
    )
    for item in canonical:
        if not isinstance(item, dict):
            continue
        iid = item.get("id")
        iname = _norm(item.get("name"))
        if (iid is not None and iid in live_ids) or (iname and iname in live_names):
            continue                                # schon vorhanden -> nicht anfassen
        new = dict(item)
        if "sort_order" in new:                     # neue Eintraege ans Ende sortieren
            max_sort += 1
            new["sort_order"] = max_sort
        merged.append(new)
        added.append(new.get("name", new.get("id")))
        if iid is not None:
            live_ids.add(iid)
        if iname:
            live_names.add(iname)
    return merged, len(added), added  # type: ignore[return-value]


def _write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--canonical", required=True, help="Ordner mit dem Git-Soll-Stand")
    ap.add_argument("--live", required=True, help="Ordner mit den gesicherten Nutzerdaten")
    ap.add_argument("--out", required=True, help="Zielordner (meist = canonical)")
    args = ap.parse_args(argv)

    total_added = 0
    for fn in FILES:
        canonical = _load(os.path.join(args.canonical, fn))
        live = _load(os.path.join(args.live, fn))
        result = _merge_list(canonical, live)
        merged, n = result[0], result[1]
        added_names = result[2] if len(result) > 2 else []
        if merged is None:
            continue
        _write(os.path.join(args.out, fn), merged)
        total_added += n
        if n:
            print(f"[merge] {fn}: {n} neue Standard-Eintraege ergaenzt: "
                  f"{', '.join(str(a) for a in added_names)}")
        else:
            print(f"[merge] {fn}: keine neuen Eintraege")

    print(json.dumps({"ok": True, "added": total_added}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
