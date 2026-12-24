"""Packt die App mit Fahrten in eine einzige HTML-Datei: doppelklicken, kein Internet, kein Server.

    python3 tools/fahrsimulation_app/eine_datei.py "HomeMY Simulator.html" schwellen_runde teppich_cad

Ohne Fahrten kommen alle aus daten/fahrten.json hinein. Der Arbeitsstand bleibt darin leer, er steht nur in der App.
"""

import argparse
import base64
import gzip
import json
from pathlib import Path

HIER = Path(__file__).resolve().parent
HOLEN = """<script>
{ /* Diese Datei enthält alles selbst: Was die App lädt, liegt gepackt am Ende der Seite. */
  document.documentElement.classList.add('einzeln');
  const netz = window.fetch.bind(window);
  window.fetch = async (pfad, ...mehr) => {
    const e = document.getElementById('datei:' + pfad); if (!e) return netz(pfad, ...mehr);
    const b = Uint8Array.from(atob(e.textContent), c => c.charCodeAt(0));
    return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip')));
  };
}
</script>
"""


def baue(ziel: Path, fahrten: list) -> None:
    seite = (HIER / "index.html").read_text(encoding="utf-8")
    liste = json.loads((HIER / "daten" / "fahrten.json").read_text(encoding="utf-8"))
    if fahrten:
        kennungen = {Path(e["datei"]).stem: e for e in liste}
        liste = [kennungen[f] for f in fahrten]
    dateien = {f"daten/fahrten/{e['datei']}": (HIER / "daten" / "fahrten" / e["datei"]).read_bytes() for e in liste}
    wohnungen = {json.loads(inhalt).get("zuhause") or "zuhause_1" for inhalt in dateien.values()}
    dateien["daten/fahrten.json"] = json.dumps(liste, ensure_ascii=False).encode()
    dateien.update({f"daten/{name}.json": (HIER / "daten" / f"{name}.json").read_bytes() for name in {"modell", "zuhause_1"} | wohnungen})
    stil = (HIER / "stil.css").read_text(encoding="utf-8")
    seite = seite.replace('<link rel="stylesheet" href="stil.css">', f"<style>\n{stil}</style>")
    for name in ("lib/three.min.js", "lib/OrbitControls.js", "szene.js", "app.js"):
        zeile = f'<script src="{name}"></script>'
        if zeile not in seite:
            raise SystemExit(f"{name} fehlt in index.html")
        inhalt = (HIER / name).read_text(encoding="utf-8").replace("</script", "<\\/script")
        seite = seite.replace(zeile, (HOLEN if name == "szene.js" else "") + f"<script>\n{inhalt}\n</script>")
    symbol = base64.b64encode((HIER / "symbol.png").read_bytes()).decode()
    seite = seite.replace("</head>", f'<link rel="icon" href="data:image/png;base64,{symbol}">\n</head>')
    gepackt = "\n".join(f'<script type="text/plain" id="datei:{name}">{base64.b64encode(gzip.compress(inhalt, 9)).decode()}</script>'
                        for name, inhalt in dateien.items())
    ziel.write_text(seite.replace('<script>\n{ /* Diese Datei', gepackt + '\n<script>\n{ /* Diese Datei', 1), encoding="utf-8")
    print(f"{ziel}: {len(liste)} Fahrten, {ziel.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("ziel", type=Path)
    p.add_argument("fahrten", nargs="*", help="Kennungen aus daten/fahrten.json")
    a = p.parse_args()
    baue(a.ziel, a.fahrten)
