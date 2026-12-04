# TREMPE — guide d'utilisation du logo

**TREMPE** — *Durcissement N-k des réseaux IP*

La trempe est le traitement qui durcit l'acier ; « avoir de la trempe », c'est tenir bon.
Le symbole est un **T dessiné en réseau** : un lien de la barre est **coupé** (en rouge),
et le T tient quand même grâce à son **fût renforcé**. C'est toute la méthode en une image :
l'attaquant coupe, le défenseur renforce, le réseau tient.

## Fichiers

| Usage | Fichier |
|---|---|
| Logo principal (fond clair) | `trempe-horizontal.svg` |
| Logo vertical (page de titre, affiche) | `trempe-stacked.svg` |
| Fond foncé | `trempe-horizontal-reversed.svg`, `trempe-stacked-reversed.svg` |
| Symbole seul | `trempe-symbol.svg` (fond foncé : `trempe-symbol-reversed.svg`) |
| Petite taille (≤ 32 px) | `trempe-symbol-small.svg` (formes épaissies, coupure élargie) |
| Mot seul | `trempe-wordmark.svg` |
| Une couleur | `export/*/…-black.svg`, `…-white.svg`, `…-mono-0e6e8c.svg` |
| PNG prêts à l'emploi | `export/horizontal/*.png`, `export/stacked/*.png` |
| Favicon et icônes web | `export/symbol/` (`favicon.ico`, `favicon.svg`, `icon-192/512.png`, `apple-touch-icon.png`, `site.webmanifest`, `head-snippet.html`) |
| Présentation | `presentation.html`, `slides/slide-01…05.png` |

Toutes les lettres sont dessinées en tracés : aucune police n'est nécessaire pour afficher le logo.

## Couleurs

| Rôle | HEX | RGB | Usage |
|---|---|---|---|
| Bleu réseau | `#0E6E8C` | 14, 110, 140 | symbole, couleur principale |
| Rouge coupure | `#DC3C3D` | 220, 60, 61 | uniquement le lien coupé du symbole |
| Encre | `#172B3A` | 23, 43, 58 | mot TREMPE, fond foncé |
| Vert renfort | `#1D9E75` | 29, 158, 117 | couleur d'accompagnement (graphiques, « renforcé ») — pas dans le logo |
| Blanc | `#FFFFFF` | 255, 255, 255 | fond, version inversée |

Ce sont les couleurs du tableau de bord Streamlit : le logo et l'outil parlent la même langue.

## Zone de protection et tailles minimales

- **Zone de protection** : autour du logo, laisser un espace libre au moins égal au **diamètre d'un nœud**
  du symbole (≈ 20 % de la hauteur du symbole).
- **Symbole** : 16 px minimum à l'écran, avec `trempe-symbol-small.svg` en dessous de 32 px.
- **Logo horizontal** : 120 px de large minimum à l'écran, 30 mm à l'impression.
- **Logo vertical** : 80 px de large minimum, 20 mm à l'impression.

## Fonds autorisés

- Blanc ou gris très clair : version couleur.
- Encre `#172B3A`, noir ou bleu réseau : version inversée (blanc + nœud rouge) ou blanche.
- Photo ou fond chargé : version blanche ou noire sur une zone calme uniquement.

## À ne pas faire

- Recolorer le nœud coupé autrement qu'en rouge (ou que dans la couleur unique d'une version monochrome).
- « Réparer » la coupure, ajouter des nœuds ou des liens au symbole.
- Déformer, incliner, ajouter une ombre, un contour ou un dégradé.
- Réécrire TREMPE dans une autre police : utiliser les fichiers fournis.
- Changer l'espacement ou le rapport de taille entre le symbole et le mot.

## Intégration rapide

- **Rapport LaTeX** : convertir `trempe-horizontal.svg` en PDF (Inkscape, ou un convertisseur en ligne)
  puis `\includegraphics[height=1.2cm]{trempe-horizontal.pdf}` sur la page de titre.
- **Streamlit** : `st.set_page_config(page_title="TREMPE", page_icon="branding/trempe/export/symbol/favicon-32.png")`
  et `st.logo("branding/trempe/trempe-horizontal.svg")`.

## Notes de remise

- Tests faits : rendu à 16/32/64/96 px, une couleur, inversé ; audit SVG (score 99/100, angles du M alignés à 60°).
- L'icône d'application exportée est en une couleur (blanc sur bleu) : le nœud coupé y reste lisible par la coupure.
- **Non vérifié** : disponibilité du nom « TREMPE » (marques, noms de produits existants) — à vérifier avant
  tout usage public au-delà du projet.
