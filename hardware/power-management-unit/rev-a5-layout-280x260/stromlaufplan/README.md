# Stromlaufplan PMU Rev A5 (Entwurf)

[HomeMy_PMU_RevA5_Stromlaufplan.pdf](HomeMy_PMU_RevA5_Stromlaufplan.pdf) ist der unveränderte Export aus KiCad 10 (21 Seiten, Verbindungen über Netznamen). Maßgeblich bleibt das KiCad-Projekt `../kicad/`. Neu ausgeben:

```bash
kicad-cli sch export pdf -o stromlaufplan/HomeMy_PMU_RevA5_Stromlaufplan.pdf kicad/HomeMy_PMU_RevA.kicad_sch
```

Eine nach Baugruppen gezeichnete Fassung gibt es nur für [A3](../../rev-a3-layout-280x260/stromlaufplan/README.md). Sie hilft weiter beim Verstehen; die Unterschiede stehen in [AENDERUNGSLISTE_A4.md](../../rev-a4-layout-280x260/AENDERUNGSLISTE_A4.md) (Blätter `11_a4_leistung` und `12_a4_steuerung`) und [AENDERUNGSLISTE_A5.md](../AENDERUNGSLISTE_A5.md) (Blätter `13_a5_schalter` und `14_a5_freigabe`).

Keine Freigabe: Alle Freigaben in `../release-status.json` sind `false`.
