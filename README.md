# Brand Color Intelligence

> **La couleur d'une marque dépend-elle de son secteur, de son époque, de son pays ?**
> Une analyse data de plus de 1 000 identités visuelles d'entreprises, menée par une designer graphique devenue data analyst.

**→ [Lire la data story et explorer la roue interactive](https://ambrebanny.github.io/brand-color-intelligence/)**

![La roue chromatique des marques](outputs/apercu-affiche.png)

## Questions
1. **Secteur** : la tech est-elle vraiment bleue ? L'alimentaire, rouge ? *(chi², V de Cramér, résidus standardisés)*
2. **Époque** : les marques récentes sont-elles plus saturées, plus colorées, plus minimalistes ? *(Spearman, analyse par période de 20 ans)*
3. **Panorama** : quelles familles de couleurs dominent le paysage des marques ?

## Résultats clés (1 340 marques)
- **Le luxe s'habille de noir** : 57 % des marques de luxe ont un logo noir, contre 23 % en moyenne.
- **La tech n'est pas plus bleue que les autres** (31 % contre 32 %) : le vrai secteur bleu, c'est la **finance** (44 %).
- **L'alimentaire voit rouge** : 34 % de logos rouges, contre 20 % en moyenne ; le bleu y tombe à 17 %.
- **Les marques récentes ne sont pas plus colorées** : aucune corrélation entre l'année de création et la saturation (ρ = 0,03, p = 0,25).
- Le lien secteur × couleur est significatif (χ², p = 1,4 × 10⁻¹¹), mais modéré (V de Cramér = 0,15).

## Pipeline

```
Wikidata (SPARQL) ──► collect.py ──► data/raw/companies.csv
Wikimedia Commons ──►            └─► data/logos/*.png
                                         │
                      colors.py  ◄───────┘  k-means sur les pixels, fond retiré
                          │
                          ▼
              data/processed/logo_colors.csv
                          │
                      analyze.py  ── DuckDB (sql/*.sql) + scipy
                          │
                          ▼
                     outputs/*.csv  ──► dashboard + data story
```

| Étape | Fichier | Ce qu'elle fait |
|---|---|---|
| Collecte | `src/collect.py` | Entreprises notables (≥ 15 articles Wikipédia) avec logo, secteur, date de création et pays ; téléchargement des logos en PNG |
| Couleurs | `src/colors.py` | Retire la transparence et le fond uniforme, extrait 5 couleurs (k-means), puis désigne la **couleur de marque** : la teinte chromatique dominante (≥ 10 %), ou à défaut le noir/gris/blanc |
| Secteurs | `src/sectors.py` | Regroupe les centaines de secteurs Wikidata en 11 macro-secteurs |
| Analyse | `src/analyze.py`, `sql/` | Tables SQL (DuckDB) et tests statistiques |
| Data story | `src/story.py` | Page éditoriale : 4 résultats clés, graphiques interactifs, méthode et limites, roue intégrée. Dossier `docs/` prêt pour GitHub Pages |
| Visualisation | `src/wheel.py` | **La roue chromatique des marques** : chaque marque est un point dans sa couleur (angle = teinte, distance au centre = année de création, taille = notoriété), filtrable par secteur, exportable en affiche SVG |

## Lancer le projet

```bash
pip install -r requirements.txt
export BCI_CONTACT="https://github.com/<toi>/brand-color-intelligence"  # exigé par Wikimedia
python -m src.collect      # environ 15 min (logos SVG rendus en PNG localement), --reuse pour reprendre
python -m src.colors
python -m src.analyze
python -m src.wheel        # -> outputs/wheel.html (roue chromatique interactive + export affiche)
python -m src.story        # -> docs/index.html (data story, publiable avec GitHub Pages)
python -m pytest           # tests
```

## Choix méthodologiques
- **Notoriété** : le nombre de sitelinks Wikidata (articles Wikipédia liés) sert de filtre, pour garder les marques que le public connaît.
- **Familles de teintes** : bornes HSL choisies à l'œil de designer (rouge < 15°, orange < 40°, jaune < 65°, vert < 165°, cyan < 195°, bleu < 255°, violet < 290°, rose < 345°).
- **Limites** : Wikidata est biaisé vers les entreprises occidentales et le logo enregistré n'est pas toujours le plus récent. Un logo peut aussi être « bleu » par sa couleur dominante tout en étant perçu autrement.

## Sources
Données : [Wikidata](https://www.wikidata.org) (CC0). Logos : [Wikimedia Commons](https://commons.wikimedia.org). Les logos sont des marques déposées de leurs propriétaires : ils servent ici uniquement à l'analyse et ne sont pas redistribués dans le repo.
