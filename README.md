# Usine – worker vidéo

Transforme un script (découpé en segments) en vidéo verticale 1080×1920 prête pour TikTok, Shorts et Reels :
voix française (Piper), sous-titres animés mot par mot, titre d'accroche, chiffres clés, graphiques,
images avec travelling, barre de progression, musique qui baisse sous la voix, puis envoi sur Google Drive.

Il tourne sur ton VPS, dans Coolify, **sans GPU et sans abonnement**. Il fabrique une vidéo à la fois
(environ 1 minute de calcul par vidéo) et n'est joignable que depuis n8n, jamais depuis Internet.

---

## 1. Mettre le code sur GitHub (5 min)

1. Sur GitHub, crée un nouveau dépôt nommé `usine-worker` en **Public**. Le code ne contient aucun secret : la clé API se règle dans Coolify.
2. Sur la page du dépôt, clique sur **« uploading an existing file »** et glisse **tout le contenu** du dossier `usine-worker` : `app/`, `fonts/`, `examples/`, `Dockerfile`, `docker-compose.yml`, etc.
3. Clique sur **Commit changes**.

## 2. Déployer dans Coolify (10 min, dont environ 5 min d'attente)

1. Ouvre ton projet, puis **+ New → Public Repository**, et colle l'adresse de ton dépôt GitHub.
2. Build Pack : **Docker Compose**. Docker Compose Location : `/docker-compose.yml`.
3. Dans **Environment Variables**, ajoute :
   - `API_KEY` : un mot de passe long. Pour le générer, lance sur le serveur `openssl rand -hex 24`, puis garde-le dans KeePass.
   - `RCLONE_REMOTE` : `gdrive:usine-videos` (valeur par défaut, le dossier Drive où arriveront les vidéos).
4. Dans **General**, coche **« Connect to Predefined Network »**. C'est ce qui permet à n8n de parler au worker.
5. Ne mets **aucun domaine** : le worker reste privé.
6. Clique sur **Deploy**. Le premier déploiement est long, car il télécharge FFmpeg et les voix françaises.

## 3. Vérifier que tout marche

Sur le serveur, en SSH :

```bash
# Nom exact du conteneur du worker
docker ps --format '{{.Names}}' | grep usine-worker

# Test complet : fabrique la vidéo d'exemple (remplace NOM et TA_CLE)
docker exec NOM sh -c 'curl -s -X POST localhost:8000/jobs -H "X-API-Key: TA_CLE" -H "Content-Type: application/json" -d @/app/examples/demo-job.json'

# Environ 1 minute plus tard : état de la vidéo
docker exec NOM sh -c 'curl -s localhost:8000/jobs/demo-regle-72 -H "X-API-Key: TA_CLE"'
```

Quand l'état passe à `"status":"done"`, la vidéo est sur ton Drive dans `usine-videos/business/`.

**Depuis n8n**, le worker se joint à l'adresse `http://NOM:8000`, où NOM est le nom trouvé ci-dessus.

## 4. Brancher n8n

Utilise un nœud **HTTP Request** :
- Méthode `POST`, URL `http://NOM:8000/jobs`
- Header `X-API-Key` : ta clé
- Body (JSON) : le job (voir ci-dessous), avec `callback_url` égal à l'URL d'un nœud **Webhook** de n8n

À la fin du rendu, le worker appelle ce webhook avec le résultat : `status`, `duration`, `drive_path`, `warnings`, ainsi que ton champ `meta`, par exemple l'identifiant de la ligne NocoDB à mettre à jour.

## 5. Format d'un job

```json
{
  "id": "ia-2026-12-07-01",
  "account": "ia",
  "hook": "Cette IA gratuite remplace 3 logiciels payants",
  "music": "random",
  "speed": 1.0,
  "segments": [
    {"text": "Première phrase, dite par la voix.", "accent": "3 logiciels"},
    {"text": "Une phrase avec un graphique derrière.",
     "chart": {"type": "bar", "title": "Titre du graphique", "labels": ["A", "B"], "values": [10, 25], "unit": "%", "source": "Insee"}},
    {"text": "Une phrase avec une image (adresse web ou fichier).", "image": "https://exemple.org/photo.jpg"}
  ],
  "callback_url": "http://n8n-xxxx:5678/webhook/video-terminee",
  "meta": {"nocodb_row": 42}
}
```

| Champ | Rôle |
|---|---|
| `account` | `ia`, `business`, `story` ou `default` : couleurs de la vidéo et dossier sur Drive |
| `hook` | Grand titre affiché pendant les 3 à 4 premières secondes |
| `segments[].text` | Ce que dit la voix (une ou deux phrases par segment) |
| `segments[].accent` | Chiffre ou mot fort affiché en grand pendant le segment (facultatif) |
| `segments[].chart` | Graphique en barres (`bar`) ou en courbe (`line`), généré automatiquement (facultatif) |
| `segments[].image` | Image en fond, avec un lent travelling (facultatif). Utilise des images libres de droits. |
| `music` | Nom d'un fichier de `/data/music`, `random` pour en tirer une au hasard, ou rien |
| `voice` | `fr_FR-siwis-medium` (voix féminine, par défaut) ou `fr_FR-tom-medium` (voix masculine) |
| `speed` | Vitesse de la voix (1.0 = normale, 1.1 = un peu plus rapide) |

**Durée :** compte **200 à 230 mots** au total pour dépasser 61 secondes, le seuil du Creator Rewards. Si la vidéo est plus courte, le worker la fabrique quand même et le signale dans `warnings`.

## 6. Ajouter des musiques

Utilise uniquement des musiques libres de droits, par exemple celles de la bibliothèque audio de YouTube. Copie-les dans le worker :

```bash
docker exec NOM mkdir -p /data/music
docker cp ma-musique.mp3 NOM:/data/music/
```

## 7. En cas de problème

- **Logs du worker :** dans Coolify, ouvre le service puis **Logs**.
- **Une vidéo en erreur :** `GET /jobs/<id>` donne le message exact dans le champ `error`.
- Après un redémarrage, les vidéos en attente reprennent toutes seules.
- Les vidéos restent 3 jours sur le serveur (`KEEP_DAYS`), puis sont supprimées : l'original est sur Drive.
