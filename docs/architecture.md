# Architecture technique — CyberV Yummy

Ce document décrit l'architecture **telle qu'elle est implémentée** dans le dépôt. Il ne décrit pas de fonctionnalité prévue mais absente du code. Pour l'installation et l'utilisation, voir le [README](../README.md).

## 1. Architecture générale

L'application est un site web de commande pour restaurant, composé de quatre services Docker :

| Composant | Image | Responsabilité |
|---|---|---|
| **Nginx** | `nginx:1.27-alpine` | Point d'entrée. Transmet toutes les requêtes HTTP et WebSocket à l'application. |
| **Application FastAPI** | image `malyxus/cyberv-yummy` (Python 3.11) | API REST (`/api/...`), WebSocket `/ws`, et service des pages statiques du dossier `frontend/` et des photos (`/uploads`). Contient toute la logique métier. |
| **PostgreSQL** | `postgres:15-alpine` | Stockage persistant : employés, menu, tables, commandes, historique. Deux triggers appliquent des règles métier. |
| **Redis** | `redis:7-alpine` | Canal Pub/Sub utilisé par le WebSocket `/ws`. Il ne stocke aucune donnée métier. |

Il n'y a pas de framework JavaScript : le site est composé de pages HTML et de modules JavaScript (`frontend/assets/js/`) qui appellent l'API.

## 2. Schéma d'architecture

```
 Navigateur (client, cuisinier, gérant)
        │  HTTP / WebSocket
        ▼
   ┌─────────┐
   │  Nginx  │  :8080 (hôte) → :80 (conteneur)
   └────┬────┘
        │  proxy_pass http://app:8000  (en-têtes Upgrade conservés)
        ▼
   ┌─────────────────────────────────────────────┐
   │ Application FastAPI (uvicorn)  :8000        │
   │  • routeurs /api/...                        │
   │  • WebSocket /ws                            │
   │  • pages statiques (frontend/) et /uploads  │
   └───────┬───────────────────────────┬─────────┘
           │ psycopg2                  │ redis.asyncio
           ▼                           ▼
     ┌────────────┐              ┌───────────┐
     │ PostgreSQL │              │   Redis   │
     │ (données)  │              │ (Pub/Sub) │
     └────────────┘              └───────────┘
```

Deux volumes Docker persistent les données : `postgres_data` (base) et `uploads_data` (photos envoyées par le gérant). Redis n'a pas de volume.

## 3. Architecture du backend

### Organisation du code (`app/`)

| Fichier | Rôle |
|---|---|
| `main.py` | Crée l'application, enregistre les routeurs, monte `/uploads` et le site statique (en dernier), expose `/health` et `/metrics`, et contient le middleware qui journalise et compte les requêtes HTTP. Au démarrage, appelle `bootstrap()` (compte gérant, données de démonstration) ; une erreur de base n'empêche pas le démarrage. |
| `config.py` | `SECRET_KEY` (aléatoire avec avertissement si absente), fuseau horaire, dossier des photos, nom et durée du cookie de session. |
| `db.py` | `dsn()` lit `DATABASE_URL` (erreur si absente). `cursor()` ouvre une connexion par appel, avec une transaction : commit si tout va bien, rollback sinon. Il n'y a pas de pool de connexions. |
| `security.py` | Hachage des mots de passe, jetons de session signés, dépendance `require_role(...)`. |
| `order_status.py` | `change_status()` : point unique de validation des changements de statut (voir section 5). |
| `seed.py` | Création du compte gérant depuis `.env` ; avec `DEMO_DATA=1`, menu avec photos, employés de démonstration et commandes fictives. |

### Routeurs

| Routeur | Préfixe | Accès | Contenu |
|---|---|---|---|
| `auth` | `/api/auth` | public / connecté | Connexion, déconnexion, utilisateur courant. |
| `public` | `/api` | public | `GET /api/menu`. |
| `commandes` | `/api` | public | Options de commande, création d'une commande (limitée par IP), consultation par jeton de suivi. |
| `suivi` | `/api/suivi` | public (jeton de suivi) | Temps d'attente estimé, annulation par le client. |
| `cuisine` | `/api/cuisine` | rôle `cuisinier` | Liste des commandes actives, changement de statut. |
| `admin` | `/api/admin` | rôle `gerant` | Catégories, plats, photos, employés, statistiques, commandes. |
| `admin.staff` | `/api/staff` | `gerant` et `cuisinier` | Disponibilité d'un plat. |
| `ws` | `/ws`, `/ws-test` | public | WebSocket et page de test. |
| (dans `main.py`) | `/health`, `/metrics` | public | Supervision (voir « Observabilité » ci-dessous). |
| `salle`, `caisse`, `qr` | — | — | **Fichiers vides**, pas encore implémentés. |

La liste complète et exacte des routes est dans [`openapi.json`](openapi.json).

### Authentification

* Les employés se connectent avec email et mot de passe (`POST /api/auth/login`).
* Le mot de passe est haché avec **scrypt** (sel aléatoire de 16 octets).
* La session est un cookie `yummy_session` valable 8 heures, contenant l'identifiant de l'employé et une date d'expiration, signés en **HMAC-SHA256** avec `SECRET_KEY`. Le cookie est `HttpOnly` et `SameSite=Lax`.
* À chaque requête protégée, `require_role` vérifie la signature, relit l'employé en base (il doit exister et être actif) et contrôle son rôle : 401 si non connecté, 403 si le rôle est refusé.
* Les clients n'ont pas de compte. Ils suivent leur commande grâce à un **jeton de suivi** (UUID aléatoire propre à chaque commande).

### Accès à la base

Les routeurs utilisent `psycopg2` avec des requêtes SQL paramétrées, sans ORM. Les prix sont relus dans la base à la création d'une commande, et un plat indisponible ou archivé est refusé.

### Redis et WebSocket

* `GET /ws` (WebSocket) : à la connexion, le serveur s'abonne au canal Redis `ws:broadcast`. Un message `ping` reçoit la réponse `pong` ; tout autre message est publié sur le canal et diffusé à tous les clients connectés.
* **Limite actuelle :** aucun routeur métier ne publie sur ce canal. Les changements de statut ne sont donc pas poussés par WebSocket : l'écran cuisine interroge `/api/cuisine/commandes` toutes les 10 secondes, et la liste des commandes du gérant toutes les 5 secondes.

### Observabilité

* **`GET /health`** teste PostgreSQL (délai de 3 s) et Redis (délai de 2 s) séparément. Réponse `200` `{"status":"OK","database":"connected","redis":"connected"}`, ou `503` avec `"status":"ERROR"` et `"unavailable"` pour le service en échec. Aucun détail technique n'est renvoyé au client ; l'exception est écrite dans les logs.
* **`GET /metrics`** renvoie `orders_in_progress` (commandes `recue` ou `en_preparation`), `orders_today` (commandes créées aujourd'hui dans le fuseau du restaurant), `request_count` et `average_response_time_ms`. Les deux derniers compteurs sont gardés en mémoire dans le processus : ils repartent de zéro au redémarrage et ne sont pas partagés entre plusieurs processus.
* **Middleware HTTP** (`request_logging_middleware`) : mesure chaque requête, alimente ces compteurs et écrit un message de log (module `logging`, niveau INFO) avec la méthode, le chemin, le code et la durée. Le chemin journalisé est le **modèle de route** (ex. `/api/suivi/{token}`), pour qu'un jeton de suivi n'apparaisse jamais dans les logs.
* **Changements de statut** : `change_status` écrit un message de log avec l'identifiant de la commande, l'ancien et le nouveau statut et le rôle de l'acteur (pas l'identifiant de l'employé).

Détails : `OBSERVABILITY.md`.

## 4. Architecture de la base de données

Le schéma est dans `db/init.sql`. Il n'est chargé automatiquement que sur un volume PostgreSQL vide ; il n'y a pas de système de migration.

### Types énumérés

| Type | Valeurs |
|---|---|
| `role_employe` | `serveur`, `cuisinier`, `caissier`, `gerant` |
| `mode_commande` | `sur_place`, `a_emporter` |
| `statut_commande` | `recue`, `en_preparation`, `prete`, `servie`, `annulee`, `remboursee` |
| `mode_paiement` | `especes`, `en_ligne` |
| `statut_paiement` | `en_attente`, `paye`, `rembourse` |

### Tables

| Table | Contenu |
|---|---|
| `employes` | Comptes du personnel : nom, prénom, email unique, hachage du mot de passe, rôle, actif. |
| `categories` | Catégories du menu (nom unique, ordre d'affichage). |
| `plats` | Plats : catégorie, prix, photo, temps de préparation, `disponible`, `archive`. |
| `options_plat` | Options d'un plat (ex. cuisson). Contient des données de départ pour le burger, mais **l'API ne la lit ni ne l'écrit** (sauf pour la supprimer avec un plat). |
| `tables_restaurant` | Tables : numéro unique, capacité, `qr_token` (UUID), active. |
| `commandes` | Commande : numéro `CMD-xxxxxx`, jeton de suivi, mode, statut, table (obligatoire si sur place), serveur, client, mode et statut de paiement, totaux, horodatages. |
| `lignes_commande` | Lignes d'une commande : plat, nom et prix copiés au moment de la commande, quantité, options (JSONB), commentaire. |
| `historique_statuts` | Journal de chaque changement de statut : ancien, nouveau, employé, date. |

### Relations

```mermaid
erDiagram
    categories ||--o{ plats : contient
    plats ||--o{ options_plat : "a pour options"
    plats ||--o{ lignes_commande : "est commande dans"
    commandes ||--|{ lignes_commande : contient
    tables_restaurant |o--o{ commandes : "sert"
    employes |o--o{ commandes : "serveur_id"
    commandes ||--o{ historique_statuts : historise
    employes |o--o{ historique_statuts : "employe_id"
```

### Règles dans la base (triggers)

* **`trg_commande_avant_update`** (avant chaque `UPDATE` de `commandes`) : met à jour `updated_at` ; refuse l'annulation ou le remboursement si la commande n'est plus à `recue` ; renseigne `prise_en_charge_at`, `prete_at` et `terminee_at` ; écrit une ligne dans `historique_statuts`, avec l'employé lu dans le paramètre de session `app.employe_id`.
* **`trg_lignes_regles`** (avant écriture sur `lignes_commande`) : interdit toute modification des lignes dès que la commande n'est plus `recue`, et refuse l'ajout d'un plat indisponible ou archivé.

`init.sql` insère aussi des données de départ : 4 catégories, 4 tables, 7 plats et des options pour le burger. Aucun compte employé n'y figure : le gérant est créé par l'application depuis `.env`.

## 5. Cycle de vie d'une commande

### Statuts

| Statut | Signification |
|---|---|
| `recue` | Commande enregistrée (statut initial). |
| `en_preparation` | Prise en charge par la cuisine. |
| `prete` | Prête à être servie. |
| `servie` | Servie au client (état final). |
| `annulee` | Annulée (état final). |
| `remboursee` | Présent dans l'énumération, mais **aucune transition de `change_status` n'y mène**. Le remboursement d'une commande payée en ligne est enregistré par `paiement_statut = 'rembourse'`. |

### Transitions autorisées

Elles sont définies dans `TRANSITIONS` (`app/order_status.py`) et valables pour les deux modes (`sur_place`, `a_emporter`) :

| De | Vers | Rôle autorisé | Écran / accès existant |
|---|---|---|---|
| `recue` | `en_preparation` | `cuisinier` | Écran cuisine |
| `en_preparation` | `prete` | `cuisinier` | Écran cuisine |
| `prete` | `servie` | `serveur` | API seulement (l'écran salle n'existe pas) |
| `recue` | `annulee` | `client` (par jeton de suivi), `caissier` | Page de suivi du client ; pas d'écran caisse |

```mermaid
stateDiagram-v2
    [*] --> recue
    recue --> en_preparation : cuisinier
    en_preparation --> prete : cuisinier
    prete --> servie : serveur
    recue --> annulee : client ou caissier
    servie --> [*]
    annulee --> [*]
```

### Règles de `change_status`

1. Un statut demandé inconnu donne une erreur 422, un rôle non autorisé pour ce statut une erreur 403.
2. La ligne de la commande est verrouillée (`FOR UPDATE`) : deux clics simultanés ne peuvent pas appliquer deux fois le même changement.
3. Une transition absente de la table donne une erreur 409.
4. Annuler une commande payée en ligne passe aussi `paiement_statut` à `rembourse`.
5. L'employé à l'origine du changement est transmis au trigger, qui alimente `historique_statuts`.

### Cas particulier : annulation par le gérant

`POST /api/admin/commandes/{id}/annuler` ne passe pas par `change_status` : c'est un `UPDATE` direct, limité aux commandes `recue`, avec la même logique de remboursement. Un commentaire dans le code indique que cette route devrait être retirée.

### Temps d'attente

Le client voit un temps estimé une fois la commande `en_preparation`. Il est calculé à partir de `plats.temps_preparation`, avec 5 plats et 4 boissons préparés en parallèle, pour une seule commande (voir `README_F1.md`).

## 6. Architecture Docker

### Dockerfile

* Base `python:3.11-slim`. Les dépendances de production sont installées depuis `requirements.txt` avec un cache pip BuildKit, un délai de 300 s et 10 tentatives. Les outils de test sont dans `requirements-dev.txt`, hors de l'image.
* L'application s'exécute avec un utilisateur **non-root** (`appuser`), propriétaire du dossier `/app/uploads`.
* `HEALTHCHECK` toutes les 10 s : requête Python sur `http://localhost:8000/health`. Comme `/health` teste aussi Redis, le conteneur `app` est marqué `unhealthy` si Redis est injoignable (en production, Nginx attend que `app` soit `healthy` pour démarrer).
* Commande : `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
* `.dockerignore` exclut notamment `.git`, `.env`, `tests/`, `.github/`, `uploads/`, `*.md` et les fichiers `docker-compose*.yml`.

### `docker-compose.yml` (développement)

| Service | Détails |
|---|---|
| `app` | Construit l'image locale, port `8000`, variables lues dans `.env`, `DATABASE_URL` et `REDIS_URL` construites par le compose, volume `uploads_data`. Démarre quand `db` est `healthy` et `redis` démarré. |
| `db` | PostgreSQL, port `5433:5432`, volume `postgres_data`, `db/init.sql` monté en lecture seule, healthcheck `pg_isready`. |
| `redis` | Redis, port `6379:6379`, sans volume ni healthcheck. |
| `nginx` | Port `8080:80`, `nginx/nginx.conf` monté en lecture seule. |

Un fichier `docker-compose.override.yml` (ignoré par Git) permet les réglages propres à une machine.

### `docker-compose.prod.yml` (production)

* L'application utilise l'image Docker Hub `${IMAGE_NAME:-malyxus/cyberv-yummy}:${IMAGE_TAG:-v0.4.0}`, sans `build`.
* `restart: unless-stopped` sur tous les services.
* **Healthchecks sur `app`, `db` et `redis`**. Nginx démarre seulement quand `app` est `healthy`.
* Seul **Nginx est exposé** (port `8080`). L'application, PostgreSQL et Redis ne publient aucun port.
* Les variables sont passées par l'environnement avec des valeurs par défaut de démonstration (voir section 8).
* Volumes `postgres_data` et `uploads_data`.

### Nginx

`nginx/nginx.conf` définit un seul serveur sur le port 80 qui transmet tout (`location /`) à `http://app:8000`, avec HTTP/1.1 et les en-têtes `Upgrade` et `Connection` pour le WebSocket, plus `Host`, `X-Real-IP` et `X-Forwarded-For`. Il n'y a pas de TLS.

## 7. Architecture CI/CD

Le workflow `.github/workflows/ci.yml` (« CI/CD CyberV Yummy ») se déclenche sur les Pull Requests vers `main`, les push sur `main` et les tags `v*`.

```mermaid
flowchart LR
    E["PR vers main / push main / tag v*"] --> T["test-and-validate"]
    T -->|"push sur main"| P1["publish : latest + sha, amd64"]
    T -->|"tag v*"| P2["publish : vX.Y.Z, amd64 + arm64"]
    P1 --> D["deploy : compose prod + /health"]
```

### Job `test-and-validate` (toujours)

1. Démarre PostgreSQL 15 et Redis 7 comme services.
2. Installe Python 3.11 avec cache pip, puis `requirements-dev.txt`.
3. Charge `db/init.sql`, vérifie la connexion à Redis.
4. Lance le lint `flake8 .` (configuration `.flake8` : lignes de 160 caractères maximum).
5. Lance `pytest` avec la couverture : `--cov=app --cov-fail-under=80` (la CI échoue sous 80 %).
6. Valide Nginx avec `nginx -t`.
7. **Sur les Pull Requests uniquement** : construit l'image Docker (sans la publier), avec cache GitHub Actions.

### Job `publish`

S'exécute après le succès des tests, sur un push sur `main` ou un tag `v*`. Se connecte à Docker Hub avec les secrets `DOCKERHUB_USERNAME` et `DOCKERHUB_TOKEN`.

* Push sur `main` : image `linux/amd64` avec les tags `latest` et le SHA court du commit.
* Tag `v*` : image `linux/amd64` et `linux/arm64` (via QEMU) avec le tag `vX.Y.Z`.

### Job `deploy`

S'exécute après `publish`, uniquement sur un push sur `main`. Sur le runner GitHub, il récupère l'image du SHA, démarre `docker-compose.prod.yml` avec `--wait`, puis interroge `http://localhost:8080/health` jusqu'à 15 fois. En cas d'échec, il affiche les logs des conteneurs. Ce déploiement valide la stack de production sur le runner ; il ne met à jour aucun serveur distant.

## 8. Sécurité

### Mesures en place

| Domaine | Mesure |
|---|---|
| Secrets hors du code | `.env` est ignoré par Git et exclu de l'image (`.dockerignore`). `.env.example` ne contient aucun secret réel. |
| `DATABASE_URL` | Lue uniquement depuis l'environnement ; l'application refuse de se connecter si elle est absente. |
| `SECRET_KEY` | Lue depuis l'environnement. Si elle est absente, une clé aléatoire est générée à chaque démarrage, avec un avertissement. |
| Secrets GitHub | `DOCKERHUB_USERNAME` et `DOCKERHUB_TOKEN` sont stockés dans les GitHub Secrets et utilisés uniquement par les jobs `publish` et `deploy`. |
| Mots de passe | Hachage scrypt avec sel aléatoire ; comparaison en temps constant. Le compte gérant n'est créé que si `ADMIN_EMAIL` et `ADMIN_PASSWORD` sont définis. |
| Sessions | Cookie signé HMAC-SHA256, `HttpOnly`, `SameSite=Lax`, expiration 8 h ; compte et rôle revérifiés en base à chaque requête. |
| Droits | `require_role` sur les routes du personnel (401 / 403) ; l'espace `/api/admin` est réservé au `gerant`. |
| Commandes | Prix relus en base, plats indisponibles refusés, limite de commandes par minute et par IP (`ORDER_RATE_LIMIT`). |
| Photos | Taille limitée à 3 Mo, formats PNG, JPEG et WebP vérifiés par leur signature, nom de fichier aléatoire. |
| Docker | Exécution de l'application en utilisateur non-root ; en production, seul Nginx est exposé. |
| Branche `main` | Protégée : Pull Request et 1 approbation obligatoires, pas de force push. |
| Analyse du code | CodeQL et Dependabot (`.github/dependabot.yml`, mises à jour hebdomadaires) ; politique de signalement dans `SECURITY.md`. |
| CI | Job `test-and-validate` en permissions `contents: read`, lint `flake8` et seuil de couverture de 80 %. |
| Supervision | `/health` ne renvoie aucun détail technique en cas d'erreur ; les jetons de suivi ne sont pas écrits dans les logs HTTP. |

### Limites connues

* `docker-compose.prod.yml` fournit des valeurs par défaut de démonstration (mot de passe PostgreSQL, compte gérant) si elles ne sont pas définies dans l'environnement : elles doivent toujours être surchargées pour une vraie exploitation. `DEMO_DATA` y vaut `1` par défaut.
* Il n'y a pas de TLS dans la stack, et le cookie de session n'a pas l'attribut `Secure`.
* Si `SECRET_KEY` n'est pas définie, les sessions sont invalidées à chaque redémarrage.
* `/health` et `/metrics` sont accessibles sans authentification (Nginx transmet toutes les routes à l'application) ; `/metrics` n'expose que des chiffres d'activité agrégés.

## 9. Mise à jour de ce document

Ce document reflète le dépôt au moment de son écriture. À mettre à jour lorsque les routeurs `salle`, `caisse` et `qr` sont implémentés, lorsqu'une route ou un statut change, ou lorsque le workflow CI change.

### Régénérer `docs/openapi.json`

Le fichier `docs/openapi.json` est généré à partir de l'application, jamais écrit à la main. Après toute modification de l'API (route ajoutée, retirée ou modifiée), depuis la racine du projet :

```bash
source .venv/bin/activate          # après : pip install -r requirements.txt
PYTHONPATH=. python scripts/export_openapi.py
git diff docs/openapi.json         # vérifier que seules les routes attendues changent
```

Les routes de la documentation interactive (`/docs`, `/openapi.json`) sont servies par l'application en cours d'exécution ; le WebSocket `/ws` n'apparaît pas dans le schéma OpenAPI.
