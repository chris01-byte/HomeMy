# Stromlaufplan PMU Rev A4 (Entwurf)

[HomeMy_PMU_RevA4_Stromlaufplan.pdf](HomeMy_PMU_RevA4_Stromlaufplan.pdf) ist der unveränderte Export aus KiCad 10 (19 Seiten, Verbindungen über Netznamen). Maßgeblich bleibt das KiCad-Projekt `../kicad/`. Neu ausgeben:

```bash
kicad-cli sch export pdf -o stromlaufplan/HomeMy_PMU_RevA4_Stromlaufplan.pdf kicad/HomeMy_PMU_RevA.kicad_sch
```

Eine nach Baugruppen gezeichnete Fassung gibt es nur für [A3](../../rev-a3-layout-280x260/stromlaufplan/README.md). Sie hilft weiter beim Verstehen; die Unterschiede stehen in [AENDERUNGSLISTE_A4.md](../AENDERUNGSLISTE_A4.md), neue Teile auf den Blättern `11_a4_leistung` und `12_a4_steuerung`.

Keine Freigabe: Alle Freigaben in `../release-status.json` sind `false`.
