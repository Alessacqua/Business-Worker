# Règles de réalisation – Usine à vidéos « In this town »

Adapté en français pour notre usine (moteur Three.js, rendu de nuit sans IA dans la boucle) à partir du dépôt
`laSenu/roblox-in-this-town` (licence MIT, © 2026 les contributeurs de roblox-in-this-town). Les mesures viennent de
l'auteur (novembre 2026, petits échantillons) : ce sont de fortes tendances, pas des lois.

## 0. Ce qu'on reprend, ce qu'on laisse
- **On reprend** : les mesures sur les vidéos qui buzzent, la structure d'histoire, la logique caméra, les visages, le jeu des
  personnages, les lieux vivants, la lumière, le son, les contrôles qualité.
- **On laisse** : Roblox Studio, le pilotage par Claude à chaque vidéo, les modèles de la boutique Roblox (licence prévue pour
  Roblox), les ids d'animations Roblox. Chez nous : décors Kenney / Poly Pizza, animations et visages faits maison.
- **Règle d'or** : l'histoire décide. Une même chaîne a fait 140 000 likes avec une histoire et 5 500 avec la suivante.
  La qualité technique ne rend pas viral, mais son absence peut couler une bonne histoire.
- **Attention** : depuis début novembre 2026, le format est inondé de vidéos IA faites en un clic. Les formats changent toutes
  les quelques semaines : regarder ce qui marche sur les 1 à 2 dernières semaines avant une série.

Trois couches à ne jamais mélanger :
1. **Socle technique (toujours)** : pas de scintillement, caméra jamais dans un mur, sous-titres synchronisés.
2. **Base mesurée (par défaut)** : les chiffres ci-dessous, codés comme valeurs par défaut du moteur.
3. **Style (choix d'Alessio)** : ton, couleurs, caméra, sous-titres… réglable par compte.

## 1. Pour Ollama : écrire l'histoire (va dans la consigne de l'Usine 3)
Structure qui marche (modèle, pas loi ; les histoires courtes fusionnent des étapes) :
1. **La règle** dès la 1re phrase, dite comme une évidence : « Dans cette ville, … » (souvent « … sauf moi »).
2. **Comment ça marche** : un exemple concret, avec un chiffre.
3. **L'enjeu** : un petit cas et un énorme cas de la règle.
4. **La vie en ville** sous cette règle (une habitude, une légende).
5. **« Et moi »** : la place du héros, souvent l'exception.
6. **Une personne** qu'on reverra, avec des détails qui reviendront (un nom, un objet, une manie).
7. **Le problème**, puis **des essais ratés** (trois, c'est classique), puis **la dernière chance**.
8. **Le grand moment**, puis **le retournement** : une fin qui renverse le début ou révèle le sens des détails plantés.

Règles d'écriture :
- Une phrase par temps fort. Prénoms et chiffres précis plutôt que mots vagues. Dialogues entre guillemets.
- **Chiffres en lettres** (« dix-huit heures trente ») : meilleure voix, sous-titres justes.
- Chaque phrase doit pouvoir **se montrer**. Sinon, la réécrire ou prévoir un insert (panneau, téléphone, horloge).
- Planter 2 ou 3 détails tôt qui reviennent à la fin.
- Finir sur un appel au commentaire lié à la règle, ou « partie 2 bientôt ».
- Genres qui marchent en ce moment : étrange/horreur, mondes à règle, héros sombres, histoires émouvantes, contes revisités.
- **Ce qui fait un flop** : un simple moment ou une liste de trucs bizarres ; une ouverture vague (« voici l'histoire de… ») ;
  rien qui revient ; aucune raison de commenter.

**Durée** : elle suit l'histoire. Vidéos à succès : 56 à 180 s, médiane environ 100 s.
Narrateur vivant : 3,5 à 4,7 mots par seconde (≈ 4 mots/s pour estimer).

## 2. L'accroche (3 premières secondes) – contrôlée par le moteur
- Un personnage **grand, net et lisible avant 1,5 s** : 11 vidéos à succès sur 12, 0 flop sur 5. Idéalement dès la 1re image.
- La règle se voit sur ce personnage tout de suite (compréhensible sans le son).
- Image propre : sujet centré, rien devant. Plan moyen (tête = 10 à 15 % de la hauteur), ou serré puis recul en ~1 s.
- **À éviter** : lieu vide, image sombre, personnages minuscules, un objet, deux gros plans d'affilée, vue aérienne avec un arbre devant.

## 3. Caméra (valeurs par défaut du moteur ; le LLM n'y touche que pour un effet)
**Lieux, pas plans** : peu de lieux (2 à 5 par histoire), revisités sous de nouveaux angles. Dans les vidéos à succès,
49 à 83 % des coupes restent dans le même lieu (18 à 33 % dans les flops).

**Caméra « joueur » par défaut** (testée, nettement meilleure que la caméra à hauteur d'yeux) :
- Objectif large : champ de vision 55 à 70°.
- Au-dessus des têtes, regard vers le bas de 15 à 30°.
- Le sujet **et** le lieu avec ses gens dans l'image. Filmer par-dessus quelque chose (épaule, comptoir, cadre de porte).
- Deux personnes ou plus dans l'image 40 à 60 % du temps.

**Taille de plan selon la phrase** :
| La phrase parle de… | Plan |
|---|---|
| Nouveau lieu, nouveau jour, foule, « tout le monde » | Large (tête ~6 %) ou drone ; un nouveau lieu a son plan large dans ses 2 premières s |
| Ce que fait le corps (marche, chute, course), comique physique | En pied (tête ~12 %) |
| Narration normale, deux personnages ensemble | Moyen (tête ~20 %) |
| Sentiment, décision, réplique | Moyen depuis la caméra joueur, en avançant ; plan rapproché seulement pour LA réaction clé |
| Chute, choc, retournement | Gros plan court (≤ 1 à 1,5 s), jamais deux d'affilée |
| Un objet nommé (horloge, panneau, téléphone) | Insert : 0,5 s + 0,25 s par mot écrit dessus |

Répartition visée : ~50 % large/en pied, 30-40 % moyen, 10-15 % rapproché/gros plan, 5-10 % inserts.
(Histoires dramatiques : jusqu'à un tiers de gros plans.)

**Bouger ou couper** : par défaut la caméra glisse d'une position à la suivante en 1,5 à 3 s. On coupe quand : le lieu ou le
temps change ; une chute tombe (coupe pile sur le mot fort, puis tenir ≥ 1 s) ; la réaction d'un autre personnage compte
(0,8 à 1,5 s) ; un objet doit être lu ; ou il faudrait tourner de plus de 90°.
- Le nouveau plan arrive sur le mot qui le nomme (0 à 3 images en avance).
- Au moins un changement visible par phrase ; jamais d'image figée plus de 3 s (sauf effet voulu).
- Deux plans du même sujet : au moins 30° d'écart ou ×1,5 de taille, sinon ça fait « faux raccord ».
- Respecter la règle des 180° entre deux personnages qui se parlent.
- Pendant un dialogue : caméra fixe, coupes entre ceux qui parlent.

**Mouvements** : drone (ouverture, 2,5-5 s) ; suivi (caméra en retard de 0,2-0,4 s) ; travelling avant (tension, 2-4 s) ;
recul (révélation, 1,5-3 s) ; orbite (20 à 60°, jamais > 90°) ; panoramique éclair (changement de lieu, 6-10 images) ;
tremblement (choc, 0,3-0,6 s) ; arrêt (après une chute, 0,6-1,5 s). Toujours accélérer et ralentir en douceur (≥ 8 images).
Rotation lente ou très rapide, jamais entre les deux (sans flou de mouvement, ça saccade).
Technique : trajectoire en courbe Catmull-Rom ; mélanger la direction en angles (lacet, tangage), pas en vecteurs.

**Cadrage 9:16 (zone sûre TikTok)** : visages et éléments importants entre x 120-900 px et y 240-1260 px ; la colonne de
droite (180 px) est prise par les boutons. Yeux au tiers supérieur. Celui qui parle ou réagit est tourné à ~45° vers la caméra.
Une foule s'ouvre en fer à cheval vers la caméra, jamais en cercle de dos. Les sous-titres ne cachent jamais un visage.

**Caméra jamais dans les choses (automatique)** : ligne de vue libre entre la tête et la caméra (murs, voitures, panneaux) ;
sinon essayer 35°, 70°, 110°, puis le côté opposé ; jamais à moins de ~2,5 unités d'une tête.

## 4. Personnages et visages
- **Un héros récurrent par compte**, au look signature (une couleur, un emblème ou une pièce iconique), identique à chaque vidéo.
- Chaque personnage principal a **sa couleur forte**, différente des autres et du décor. Seconds rôles et figurants : tons calmes.
  Pas de néon, pas de motifs mélangés, pas de t-shirts avec texte. Varier les couleurs de peau.
- Seconds rôles reconnaissables à **une pièce** (toque, casquette de police, haut-de-forme).
- Chaque personnage a une **attitude** : son visage par défaut la montre (blasé, sûr de lui, sourire de mamie).
- Le plus souvent : 1 héros + 1 ou 2 partenaires à l'écran. Les seconds rôles reviennent plutôt que d'en créer de nouveaux.
- **Jeu de visages fait maison** (~25 à 30 expressions) : neutre, parle_a/b/c (bouche seule, pour la synchro labiale), clignement,
  sourire, rire, fier, regard en coin, blasé, inquiet, triste, pleure, en colère, furieux, choqué, peur, surpris, méfiant,
  déterminé, nerveux, endormi, méchant, perdu, gêné, amoureux, KO. Variante homme et femme. Traits simples et lisibles,
  plus gros que nature. Vérifier chaque visage à taille téléphone (~96 px).
- **Dosage** : visage calme qui parle la plupart du temps ; bouche qui change toutes les ~0,12 s ; **choc au maximum 2 fois par
  vidéo** (59 % de visages choqués = beaucoup trop traumatisant). Cris et efforts : un seul visage fort, pas la bouche qui parle.

## 5. Jeu et animation
- Chaque image est calculée à partir du temps t (rendu reprenable n'importe où).
- 1 à 3 poses clés par phrase : anticipation (4-8 images), mouvement, dépassement de 10-20 %, stabilisation (6-12 images), puis
  légère dérive (jamais figé net).
- Réactions 6 à 8 images après l'événement : la tête d'abord, le corps 3 à 6 images après.
- Le comique en plan large, les émotions en plan serré ; tenir au moins 1 s après une chute.
- Une marche se termine avant le prochain demi-tour. Une grosse animation (chute, danse) démarre pile sur une coupe.

## 6. Lieux vivants
- **Chaque lieu a ses gens**, qui font ce pour quoi le lieu existe (faire la queue, manger, travailler, attendre), en boucle,
  sur plusieurs profondeurs. Jamais de figurants qui dansent ou foncent vers la caméra.
- Ils réagissent ensemble à un événement (la tête d'abord, ~0,25 s après, légèrement décalés), puis se calment pendant la chute.
- Rue : des passants et 1 ou 2 voitures en plus.
- Accessoires qui racontent l'histoire (un comptoir plein de burgers), pas du bric-à-brac. Du texte dans le décor (panneaux,
  calendriers, horloges, écrans de téléphone).
- Un repère visuel par lieu, qu'on reconnaît quand l'histoire y revient. Un lieu revisité montre ce qui a changé.
- Écarter du chemin de la caméra les arbres, lampadaires et kiosques proches de l'action.
- Lieux construits en code, avec des **points nommés** (devant_cafe, lit, bureau, porte) : le scénario dit « héros au lit »,
  jamais des coordonnées.

## 7. Lumière et couleur (une ambiance par lieu)
| Ambiance (`ambiance` du schéma) | Usage |
|---|---|
| jour | vie normale, comédie ; soleil assez haut pour éclairer les rues |
| heure_doree | chaleureux, nostalgique, fin heureuse ; lumière de côté, un peu de brume |
| heure_bleue | calme, mélancolie ; ambiance froide, fenêtres et lampes chaudes |
| nuit | mystère, horreur ; lumière des lampes et fenêtres |
| interieur_chaud | maison, secrets ; lampes comme lumière principale |
| salle_froide | congélateur, hôpital |
| danger | climax ; rouge-orange qui pulse à 1-2 Hz, ou teinte rouge plein écran 1 à 3 s |
- **Les visages restent lisibles dans toutes les ambiances** : petite lumière d'appoint placée près de la caméra (nuit, pièces sombres).
- Pas de flou de profondeur de champ. Saturation dans un lieu : 0,45 à 0,75. Une couleur dominante par lieu.

## 8. Effets, stickers, son, sous-titres
- **Un effet à la fois**, avec de l'espace autour. Trop d'effets = confus (la plus grosse leçon de l'auteur).
- Pas de transparence partielle sur les corps (scintillement).
- **Stickers BD** sur les mots : traits de vitesse, « ZZZ », « ??? », « ! », horloge, « 1 HEURE PLUS TARD ». Un seul à la fois,
  0,5 à 2 s, jamais sur un visage.
- Effets plein écran (flash blanc, noir, teinte rouge, tremblement) ajoutés au montage, calés sur les mots.
- **Son** : jamais muet. Environ -14 à -16 LUFS ; musique ou ambiance 8 à 12 dB sous la voix ; bruitages sur les événements visibles.
- **Sous-titres** : chaque mot synchronisé. Par défaut : petit texte gras dans le tiers bas, 1 à 3 mots, mot fort en jaune.
  Option : un gros mot unique au centre.
- **Voix** : vivante, 3,5 à 4,7 mots/s, aucune pause de plus de 0,8 s.

## 9. Pour l'humour, la tension, le mystère (le moteur choisit selon `ton`)
- **Ne jamais ajouter d'histoire** : le moteur choisit *comment* montrer, pas *quoi*.
- **Montrer, puis surenchérir** : « un gros poulet » devient un poulet plus haut que les maisons ; « tout le monde aimait les
  burgers » devient un comptoir couvert de burgers et une queue jusque dans la rue.
- **Comédie** : échelle et chiffres exagérés ; deux réactions normales, la troisième absurde ; visage impassible au milieu du
  chaos ; pause de 0,3 à 0,6 s avant la chute ; running gag (même son, même pose).
- **Tension** : compte à rebours, travelling avant de 2 à 4 s sur la décision, tremblement à l'impact, chaque essai raté plus gros.
- **Mystère** : montrer les réactions avant la chose ; ne montrer qu'une partie (ombre, lueur derrière une porte) ; recul qui révèle.
- **Étrange / horreur** : tout le monde s'arrête d'un coup, le son tombe, tous les visages se tournent vers la caméra, une seule lampe.
- **Émotion** : lumière dorée, mouvements lents, un petit geste (main sur l'épaule, partager à manger), un seul gros plan clé.

## 10. Contrôles automatiques (validateur + rapport qualité après rendu)
| Valeur | Cible par défaut |
|---|---|
| Part de gros plans + rapprochés | 10 à 15 % (drame : jusqu'à ~33 %) |
| Deux personnes ou plus dans l'image | 40 à 60 % |
| Plus longue image figée | 3 s |
| Gros plans d'affilée | aucun |
| Visages de choc | 2 par vidéo au maximum |
| Champ de vision pour les visages serrés | 30 à 45° |
| Débit du narrateur | 3,5 à 4,7 mots/s |
| Saturation dans un lieu | 0,45 à 0,75 |
| Personnage lisible au début | avant 1,5 s |
Ces valeurs sont **réglables par compte** (fichier de config du compte), pour un autre style.

Test rapide à chaque scénario : sans le son, comprend-on chaque plan ? Chaque grande idée vient-elle d'une phrase du script ?
Y a-t-il dans chaque lieu au moins un moment qu'on aurait envie de montrer à un ami ?
