# CyberV-MenuApp — Yummy

[![CI/CD](https://github.com/Malaktk5/CyberV-MenuApp/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Malaktk5/CyberV-MenuApp/actions/workflows/ci.yml)

**Thème 15 :** Commandes de restaurant

**Équipe :** CyberV (Zemmour Sihame, Moad Kenza, Saadi Ameterrahmane, Touafek Malak, Redjradj Nicette)

---

## 1. Présentation

Yummy numérise la prise de commande d'un restaurant : le client commande depuis son téléphone, sans compte ni installation (sur place avec le numéro de table, ou à emporter). La cuisine voit les commandes à préparer et le gérant suit l'activité.

### Fonctionnalités disponibles

* **Menu :** catégories, plats (prix, photo, description, disponibilité), chargés depuis la base de données.
* **Commande client :** panier, mode **sur place** (numéro de table) ou **à emporter**, remarque par plat, note pour la cuisine.
* **Paiement :** espèces à la caisse, ou carte **simulée** (mode test : aucune donnée de carte n'est envoyée ni enregistrée).
* **Suivi client :** page `/suivi.html?t=...` avec le statut de la commande, le temps d'attente estimé (une fois la préparation commencée) et l'annulation tant que la commande est « reçue ». Voir `README_F1.md`.
* **Cuisine :** écran du cuisinier listant les commandes « reçues » et « en préparation » (les plus anciennes d'abord), avec les boutons pour passer en « en préparation » puis « prête ». L'écran se rafraîchit toutes les 10 secondes.
* **Gérant :** tableau de bord (recette, panier moyen, plats les plus vendus, heures de pointe), commandes, plats, catégories et employés.

### Périmètre

La **livraison**, le **stock** et les **avis clients** ont été retirés du périmètre.

Les écrans **salle** et **caisse** et la génération des **QR codes de table** ne sont **pas encore implémentés** : leurs routeurs (`app/routers/salle.py`, `caisse.py`, `qr.py`) sont des fichiers vides. Le passage au statut « servie » existe côté API (rôle `serveur`) mais n'a pas encore d'écran.

### Acteurs

Client (sans compte), `serveur`, `cuisinier`, `caissier` et `gerant` (comptes employés).

---

## Technologies

| Rôle | Technologie |
|---|---|
| Backend | Python 3.11, FastAPI (uvicorn) |
| Base de données | PostgreSQL 15 |
| Temps réel | Redis 7 (Pub/Sub) et WebSocket (`/ws`) |
| Reverse proxy | Nginx 1.27 |
| Tests | Pytest |
| Conteneurs | Docker et Docker Compose |
| CI/CD | GitHub Actions, Docker Hub |

Pour le détail de l'architecture : [docs/architecture.md](docs/architecture.md). Documentation de l'API : [docs/openapi.json](docs/openapi.json) (ou `/docs` quand l'application tourne).

---

## 2. Prérequis

* **Git**
* **Docker** avec **Docker Compose v2** (commande `docker compose`)
* Pour lancer les tests en dehors de Docker : **Python 3.11 ou plus** et `pip`

## 3. Configuration du fichier `.env`

Docker Compose lit un fichier `.env` à la racine du projet. Il n'est **pas versionné** (il est dans `.gitignore`) : il faut le créer à partir du modèle.

```bash
cp .env.example .env
```

Variables à renseigner :

| Variable | Rôle |
|---|---|
| `POSTGRES_DB` | Nom de la base (ex. `yummy_db`) |
| `POSTGRES_USER` | Utilisateur PostgreSQL (ex. `yummy_user`) |
| `POSTGRES_PASSWORD` | Mot de passe PostgreSQL : remplacez `change_me` |
| `SECRET_KEY` | Clé qui signe les cookies de session. Si elle est absente, une clé aléatoire est générée à chaque démarrage (avertissement dans les logs) et toutes les sessions sont invalidées au redémarrage. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Compte gérant créé au premier démarrage s'il n'existe pas. Sans elles, aucun compte n'est créé. |
| `DEMO_DATA` | À `1` : charge le menu avec photos, des employés de démonstration et des commandes fictives. À `0` par défaut. |
| `ORDER_RATE_LIMIT` | Nombre maximum de commandes par minute et par adresse IP (10 par défaut). |
| `TZ_OFFSET_HOURS` | Décalage horaire du restaurant (1 par défaut : Algérie). |

Pour générer une `SECRET_KEY` :

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

`DATABASE_URL` et `REDIS_URL` n'ont pas besoin d'être dans `.env` : `docker-compose.yml` les construit pour le service `app`.

Le mot de passe du gérant n'est créé qu'**une seule fois**. Changer `ADMIN_PASSWORD` plus tard ne modifie pas un compte existant : il faut passer par la page Employés de l'espace gérant. Les employés de démonstration (`DEMO_DATA=1`) ont des mots de passe aléatoires à réinitialiser depuis cette même page.

## 4. Installation et démarrage (développement)

```bash
docker compose up --build -d
```

Cette commande construit l'image de l'application et démarre 4 conteneurs. Au premier démarrage, PostgreSQL charge automatiquement le schéma `db/init.sql`.

Vérifier l'état des conteneurs :

```bash
docker compose ps
docker compose logs app --tail=50
```

Les 4 services doivent être `Up` (`db` doit être `healthy`). Avec `ADMIN_EMAIL` et `ADMIN_PASSWORD` définis, les logs affichent `[seed] Compte gérant créé`.

Arrêter les services (en gardant la base) :

```bash
docker compose down
```

### Réinitialiser l'environnement

Le schéma `db/init.sql` n'est chargé que si le volume PostgreSQL est vide. Après une modification du schéma :

```bash
docker compose down -v
docker compose up --build -d
```

Attention : `-v` **supprime les données** de la base et les photos envoyées.

## 5. Aperçu de l'architecture

```
Navigateur ──► Nginx (:8080) ──► Application FastAPI (:8000) ──► PostgreSQL
                                        │
                                        └──► Redis (Pub/Sub) ◄──► WebSocket /ws
```

* **Nginx** est le point d'entrée : il transmet toutes les requêtes, WebSocket compris, à `app:8000`.
* **FastAPI** expose l'API (`/api/...`) et sert aussi les pages du site (dossier `frontend/`).
* **PostgreSQL** stocke les données ; le schéma et deux triggers de règles métier sont dans `db/init.sql`.
* **Redis** relaie les messages du WebSocket `/ws`. Les écrans cuisine et gérant se mettent à jour par interrogation régulière de l'API (toutes les 10 s pour la cuisine, 5 s pour les commandes du gérant).

Détails : [docs/architecture.md](docs/architecture.md).

## 6. Services et ports

| Service | Conteneur | Rôle | Adresse sur votre machine |
|---|---|---|---|
| `nginx` | `yummy_nginx` | Reverse proxy, **point d'entrée recommandé** | http://localhost:**8080** |
| `app` | `yummy_app` | API FastAPI et site web | http://localhost:8000 |
| `db` | `yummy_postgres` | PostgreSQL | localhost:5433 |
| `redis` | `yummy_redis` | Redis | localhost:6379 |

Le port PostgreSQL **5433** est volontairement différent du port par défaut (5432) pour éviter un conflit avec une instance déjà installée.

Avec `docker-compose.prod.yml`, seul Nginx (port 8080) est exposé ; l'application, PostgreSQL et Redis restent sur le réseau interne de Docker.

### Accéder à l'application

Par Nginx (recommandé) :

* Site client : http://localhost:8080/
* Connexion du personnel : http://localhost:8080/admin/login.html (redirige vers l'écran du rôle : gérant `/admin/`, cuisinier `/staff/cuisine.html`)
* Documentation interactive de l'API : http://localhost:8080/docs
* Page de test WebSocket : http://localhost:8080/ws-test

Directement sur l'application (sans Nginx) : mêmes adresses avec le port `8000`.

### Vérifier `/health` à travers Nginx

```bash
curl -i http://localhost:8080/health
```

Réponse attendue :

```
HTTP/1.1 200 OK
Server: nginx/1.27...
{"status":"OK","database":"connected","redis":"connected"}
```

* `200` : FastAPI répond, PostgreSQL et Redis sont joignables (testés séparément).
* Si l'un des deux est injoignable, la route répond `503` avec `"status":"ERROR"` et `"unavailable"` pour le service concerné. Aucun détail technique n'est renvoyé au client ; l'erreur est écrite dans les logs du serveur.

### Métriques : `/metrics`

```bash
curl http://localhost:8080/metrics
```

Réponse (exemple) :

```
{"orders_in_progress":2,"orders_today":14,"request_count":183,"average_response_time_ms":11.42}
```

* `orders_in_progress` : commandes `recue` ou `en_preparation`.
* `orders_today` : commandes créées aujourd'hui (fuseau du restaurant).
* `request_count` et `average_response_time_ms` : compteurs du **processus en cours** ; ils repartent de zéro à chaque redémarrage.
* Cette route n'est pas protégée par une authentification. Détails : [OBSERVABILITY.md](OBSERVABILITY.md).

## 7. Lancer l'application depuis Docker Hub

L'image est publiée par la CI sur Docker Hub : [`malyxus/cyberv-yummy`](https://hub.docker.com/r/malyxus/cyberv-yummy).

| Tag | Publié quand |
|---|---|
| `latest` et `<sha>` (7 caractères du commit) | à chaque merge sur `main` (amd64) |
| `vX.Y.Z` (ex. `v0.4.0`) | à chaque tag Git `v*` (amd64 et arm64) |

`docker-compose.prod.yml` démarre la stack à partir de l'image publiée (sans `build`). Il monte `nginx/nginx.conf` et `db/init.sql` : il faut donc les avoir en local, le plus simple étant de cloner le dépôt.

```bash
git clone https://github.com/Malaktk5/CyberV-MenuApp.git
cd CyberV-MenuApp
cp .env.example .env        # puis renseigner les valeurs (voir section 3)

IMAGE_TAG=v0.4.0 docker compose -f docker-compose.prod.yml pull
IMAGE_TAG=v0.4.0 docker compose -f docker-compose.prod.yml up -d --wait
curl -i http://localhost:8080/health
```

`--wait` attend que les services `app`, `db` et `redis` soient `healthy` (chacun a un healthcheck). Sans `IMAGE_TAG`, la valeur par défaut est `v0.4.0` ; `IMAGE_NAME` vaut `malyxus/cyberv-yummy`.

Points d'attention :

* Définissez **toujours** `POSTGRES_PASSWORD`, `SECRET_KEY`, `ADMIN_EMAIL` et `ADMIN_PASSWORD` dans `.env`. À défaut, `docker-compose.prod.yml` utilise des valeurs par défaut de démonstration, et `SECRET_KEY` vide produit une clé aléatoire à chaque redémarrage.
* `DEMO_DATA` vaut `1` par défaut dans ce fichier (données de démonstration). Mettez `DEMO_DATA=0` pour une vraie exploitation.
* Les fichiers de développement et de production utilisent les mêmes noms de volumes et le même port `8080` : arrêtez l'un (`docker compose down`) avant de lancer l'autre.

## 8. Exécuter les tests Pytest

Les tests utilisent une vraie base PostgreSQL et un vrai Redis. Ils créent leurs données avec le préfixe `ZZ_TEST_` / `test-...@test.local` et les suppriment après chaque test : les autres données de la base ne sont pas touchées.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

docker compose up -d db redis

PYTHONPATH=. \
DATABASE_URL=postgresql://<POSTGRES_USER>:<POSTGRES_PASSWORD>@localhost:5433/<POSTGRES_DB> \
REDIS_URL=redis://localhost:6379 \
python -m pytest -q
```

Remplacez `<POSTGRES_USER>`, `<POSTGRES_PASSWORD>` et `<POSTGRES_DB>` par les valeurs de votre `.env`. Pour un seul fichier : ajoutez `tests/test_auth_roles.py -v` à la fin de la commande.

La CI lance aussi le lint (`flake8 .`, configuration dans `.flake8`) et exécute les tests avec la couverture : `python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=80`. Une couverture inférieure à 80 % fait échouer la CI.

| Fichier | Contenu |
|---|---|
| `test_admin.py`, `test_commandes.py` | Interface gérant et commandes clients |
| `test_auth_roles.py` | Authentification, sessions, droits par rôle |
| `test_menu_crud.py` | CRUD des plats : codes HTTP, validation, erreurs, 404 et 409 |
| `test_order_status.py` | Changements de statut des commandes et transitions autorisées |
| `test_suivi.py` | Suivi client, annulation, temps d'attente |
| `test_cuisine.py`, `test_staff_pages.py` | Écran et API de la cuisine, pages du personnel |
| `test_websocket.py`, `test_redis_websocket.py` | Route WebSocket `/ws` et relais Redis |
| `test_health.py`, `test_observability.py` | `/health`, `/metrics`, journalisation HTTP et des changements de statut |
| `test_helpers.py` | Fonctions utilitaires |

Deux tests de `test_websocket.py` sont marqués `xfail` (échec connu du client de test à la fermeture de la connexion, non observé en conditions réelles).

### Vérifier la configuration Nginx

```bash
docker run --rm --add-host app:127.0.0.1 \
  -v "$PWD/nginx/nginx.conf:/etc/nginx/nginx.conf:ro" \
  nginx:1.27-alpine nginx -t
```

Réponse attendue : `syntax is ok` et `test is successful`. L'option `--add-host app:127.0.0.1` est nécessaire : la configuration contient `app:8000`, et Nginx refuse de valider un hôte inconnu.

## 9. Workflow Git

Règles de l'équipe :

1. **Aucun push direct sur `main`.** La branche est protégée : Pull Request obligatoire, 1 approbation, pas de force push.
2. **Une branche par tâche**, nommée `feat/...`, `fix/...`, `ci/...` ou `docs/...`.
3. **Commits conventionnels et petits** : `feat:`, `fix:`, `ci:`, `docs:`.
4. **Pull Request** relue et approuvée par un coéquipier avant le merge. Le modèle `.github/pull_request_template.md` est proposé automatiquement : indiquez le quoi, le pourquoi, l'issue liée (`Closes #n`) et cochez la checklist.

```bash
git checkout main && git pull origin main
git checkout -b docs/ma-tache
# ... modifications ...
git add <fichiers>
git commit -m "docs: description courte"
git push -u origin docs/ma-tache
# puis ouvrir la Pull Request sur GitHub
```

## 10. Intégration et déploiement continus (GitHub Actions)

Le workflow `.github/workflows/ci.yml` se déclenche sur chaque Pull Request vers `main`, chaque push sur `main` et chaque tag `v*`. Il contient trois jobs :

* **`test-and-validate`** (toujours) : démarre PostgreSQL et Redis comme services, charge `db/init.sql`, vérifie Redis, lance le lint (`flake8 .`), lance Pytest avec couverture (seuil minimal de 80 % sur `app/`), valide Nginx (`nginx -t`), puis, sur les Pull Requests uniquement, construit l'image Docker (sans la publier).
* **`publish`** (push sur `main` ou tag `v*`, après le succès des tests) : se connecte à Docker Hub avec les secrets `DOCKERHUB_USERNAME` et `DOCKERHUB_TOKEN`, puis publie `latest` et le SHA du commit (`main`, amd64) ou `vX.Y.Z` (tag, amd64 et arm64).
* **`deploy`** (push sur `main`) : sur le runner GitHub, récupère l'image du SHA, démarre `docker-compose.prod.yml` avec `--wait` et vérifie `/health` à travers Nginx.

Le badge en haut de ce fichier reflète l'état du dernier run sur `main`.

### Qualité et sécurité

* La CI s'exécute avec des permissions en lecture seule (`contents: read`).
* **Dependabot** propose chaque semaine les mises à jour de dépendances (`.github/dependabot.yml`) et **CodeQL** analyse le code.
* Pour signaler une faille de sécurité : [SECURITY.md](SECURITY.md).

## 11. Retour arrière (rollback)

**Revenir à une version précédente de l'image** (les versions publiées sont visibles sur Docker Hub et dans les Releases GitHub) :

```bash
export IMAGE_TAG=v0.3.0        # exemple : la version stable précédente
docker compose -f docker-compose.prod.yml pull app
docker compose -f docker-compose.prod.yml up -d app
curl -i http://localhost:8080/health
```

Le schéma de la base n'est chargé que sur un volume vide : il n'y a pas de migration, donc changer l'image ne modifie pas la base.

**Annuler un changement de code sur `main`** : ne jamais réécrire l'historique ; créer une branche et une Pull Request qui annule le commit fautif.

```bash
git checkout -b fix/revert-xxx
git revert <sha-du-commit>
```

**Corriger des données** : restaurer une sauvegarde (section suivante).

## 12. Sauvegarde et restauration de la base

Les scripts sont dans `scripts/` et utilisent le conteneur PostgreSQL ; ils lisent `POSTGRES_USER` et `POSTGRES_DB` dans `.env`. Détails complets : [docs/backups.md](docs/backups.md).

```bash
./scripts/backup.sh                                       # crée backups/yummy_AAAAMMJJ_HHMMSS.sql.gz
./scripts/restore.sh backups/yummy_AAAAMMJJ_HHMMSS.sql.gz # restaure (demande confirmation)
./scripts/restore_test.sh                                 # test : restaure dans une base vide et compare les lignes
```

* Les sauvegardes de plus de 7 jours sont supprimées automatiquement ; le dossier `backups/` est ignoré par Git (il contient des données clients).
* Sauvegarde automatique tous les jours à 02:00 (`crontab -e`) :

```
0 2 * * * cd /chemin/vers/CyberV-MenuApp && ./scripts/backup.sh >> backups/backup.log 2>&1
```

* Pour la stack de production, indiquer le conteneur : `DB_CONTAINER=yummy_postgres_prod ./scripts/backup.sh`.
