# Observabilité de l'application Yummy

## 1. Présentation

L'observabilité permet de surveiller l'état de fonctionnement de l'application Yummy, de suivre les requêtes HTTP et de consulter des indicateurs concernant l'activité du restaurant.

La solution mise en place repose sur trois mécanismes complémentaires :

- **Healthchecks** : vérification de la disponibilité de PostgreSQL et Redis.
- **Logs applicatifs** : journalisation des requêtes HTTP et des changements de statut des commandes.
- **Métriques** : exposition d'indicateurs sur les commandes et les performances des requêtes.

Ces mécanismes sont intégrés directement dans l'application FastAPI, sans nécessiter de plateforme externe de supervision.

---

## 2. Vérification de l'état des services : `/health`

### 2.1. Fonctionnement

L'endpoint `GET /health` vérifie la disponibilité des deux services essentiels au fonctionnement de l'application :

| Service | Vérification | Configuration |
|---|---|---|
| PostgreSQL | Tentative d'établissement d'une connexion à la base de données | `DATABASE_URL` |
| Redis | Exécution d'une commande `PING` | `REDIS_URL` |

La vérification de PostgreSQL utilise la configuration fournie par `app.db.dsn()`.

La vérification de Redis utilise la bibliothèque Python `redis` et l'adresse définie dans `REDIS_URL`.

Si cette variable n'est pas renseignée, l'adresse par défaut est `redis://localhost:6379`.

### 2.2. Réponses possibles

**Lorsque les deux services sont disponibles :**

Code HTTP : `200 OK`

```json
{
  "status": "OK",
  "database": "connected",
  "redis": "connected"
}
```

**Lorsque PostgreSQL est indisponible :**

Code HTTP : `503 Service Unavailable`

```json
{
  "status": "ERROR",
  "database": "unavailable",
  "redis": "connected"
}
```

**Lorsque Redis est indisponible :**

Code HTTP : `503 Service Unavailable`

```json
{
  "status": "ERROR",
  "database": "connected",
  "redis": "unavailable"
}
```

Lorsque les deux services sont indisponibles, leurs deux états sont retournés comme `unavailable`.

### 2.3. Gestion des erreurs et sécurité

Les informations internes relatives aux connexions ne doivent jamais être exposées au client.

En cas d'échec :

- L'exception est enregistrée dans les logs du serveur.
- Le client reçoit uniquement un état générique (`unavailable`).
- Les informations sensibles, comme les noms d'hôtes, les utilisateurs, les mots de passe et les détails des exceptions, ne sont pas retournées dans la réponse HTTP.
- Le code HTTP `503` indique que l'application ne peut pas garantir la disponibilité de ses dépendances.

Les vérifications utilisent également des délais d'attente pour éviter qu'une connexion indisponible bloque trop longtemps la requête.

---

## 3. Journalisation des requêtes HTTP

### 3.1. Middleware de journalisation

Un middleware HTTP est défini dans `app/main.py`.

Il intercepte les requêtes HTTP traitées par FastAPI et enregistre les informations suivantes :

| Information | Description |
|---|---|
| Méthode HTTP | GET, POST, PUT, DELETE, etc. |
| Chemin | Route appelée par le client |
| Code HTTP | Résultat du traitement de la requête |
| Durée | Temps de traitement en millisecondes |

La durée est calculée à l'aide de `perf_counter()`.

### 3.2. Exemple de log

```text
HTTP request method=GET path=/api/commandes status=200 duration_ms=12.45
```

En cas d'exception non gérée pendant le traitement :

```text
HTTP request failed method=GET path=/api/commandes status=500 duration_ms=15.20
```

Les détails de l'exception sont alors enregistrés côté serveur.

### 3.3. Protection des données sensibles

Les URL de suivi des commandes contiennent un jeton privé permettant au client de consulter sa commande.

Pour éviter d'exposer ce jeton dans les logs, le middleware privilégie le modèle de route FastAPI plutôt que l'URL réelle.

Par exemple :

```text
/api/commandes/suivi/{token}
```

Le jeton réel n'est donc pas enregistré dans le message de journalisation.

---

## 4. Journalisation des changements de statut des commandes

La fonction `change_status()` définie dans `app/order_status.py` centralise les transitions de statut des commandes.

Une journalisation est ajoutée après la réussite de la mise à jour de la commande.

Les informations enregistrées sont :

| Information | Description |
|---|---|
| `order_id` | Identifiant de la commande |
| `old_status` | Ancien statut |
| `new_status` | Nouveau statut |
| `actor_role` | Rôle de l'utilisateur ayant effectué l'action |
| `actor_id` | Identifiant de l'employé, lorsqu'il existe |

### Exemple

```text
Order status changed order_id=42 old_status=recue new_status=en_preparation actor_role=cuisinier actor_id=7
```

Les transitions refusées ne sont pas enregistrées comme des changements réussis.

Cette journalisation complète l'historique déjà conservé dans la table PostgreSQL `historique_statuts`, alimentée par le trigger SQL défini dans `db/init.sql`.

Les logs applicatifs facilitent le diagnostic, tandis que l'historique en base conserve les transitions des commandes.

---

## 5. Exposition des métriques : `/metrics`

### 5.1. Fonctionnement

L'endpoint `GET /metrics` retourne des indicateurs agrégés sur l'activité de l'application.

Il combine :
- Des données provenant de PostgreSQL.
- Des compteurs et durées conservés en mémoire par l'application.

### 5.2. Métriques disponibles

| Métrique | Description | Source |
|---|---|---|
| `orders_in_progress` | Nombre de commandes aux statuts `recue` et `en_preparation` | PostgreSQL |
| `orders_today` | Nombre de commandes créées durant la journée courante | PostgreSQL |
| `request_count` | Nombre de requêtes HTTP enregistrées | Mémoire de l'application |
| `average_response_time_ms` | Durée moyenne de traitement des requêtes HTTP, en millisecondes | Mémoire de l'application |

Les commandes au statut `prete` ne sont pas comptabilisées dans `orders_in_progress`, car leur préparation est terminée.

### 5.3. Calcul des commandes quotidiennes

Le calcul de `orders_today` repose sur la colonne `created_at` de la table `commandes`.

La journée est déterminée à partir du fuseau horaire configuré dans `app/config.py` :

```python
TZ_HOURS = int(os.getenv("TZ_OFFSET_HOURS", "1"))
LOCAL_TZ = timezone(timedelta(hours=TZ_HOURS))
```

La valeur par défaut correspond à UTC+1, utilisée en Algérie.

La requête sélectionne les commandes dont la date de création est comprise entre minuit aujourd'hui et minuit le lendemain, dans ce fuseau horaire.

Cela permet d'éviter d'utiliser directement la date UTC du serveur pour déterminer les commandes de la journée locale.

### 5.4. Calcul des temps de réponse

Le middleware conserve deux valeurs en mémoire :

- Le nombre de requêtes terminées.
- La somme de leurs durées de traitement.

La durée moyenne est calculée à partir de ces deux valeurs.

Les accès concurrents aux compteurs sont protégés par un verrou (`threading.Lock`) afin de garantir la cohérence des mises à jour.

### 5.5. Exemple de réponse

Code HTTP : `200 OK`

```json
{
  "orders_in_progress": 8,
  "orders_today": 24,
  "request_count": 156,
  "average_response_time_ms": 12.45
}
```

Les valeurs présentées sont illustratives.

Les compteurs HTTP sont mis à jour après le traitement de chaque requête. Par conséquent, la réponse de `/metrics` représente un instantané et n'inclut pas encore la requête `/metrics` en cours de traitement.

---

## 6. Consulter les endpoints

Lorsque l'application est démarrée avec Docker Compose, les endpoints peuvent être consultés à travers Nginx.

### Vérifier l'état des services

```bash
curl -i http://localhost:8080/health
```

### Consulter les métriques

```bash
curl -i http://localhost:8080/metrics
```

### Consulter les logs de l'application

```bash
docker compose logs -f app
```

Pour consulter uniquement les derniers messages :

```bash
docker compose logs app --tail=100
```

Les messages de journalisation sont produits par le module standard `logging` de Python.

---

## 7. Tests et validation

Les mécanismes d'observabilité disposent de tests automatisés.

### 7.1. Tests des healthchecks

Fichier : `tests/test_health.py`

Les tests vérifient notamment :

- La disponibilité simultanée de PostgreSQL et Redis.
- L'indisponibilité de PostgreSQL.
- L'indisponibilité de Redis.
- L'absence de fuite d'informations sensibles dans les réponses.
- Le comportement lorsque `DATABASE_URL` est absent.

### 7.2. Tests de l'observabilité

Fichier : `tests/test_observability.py`

Les tests vérifient :

- Le calcul des commandes en cours.
- Le calcul des commandes créées aujourd'hui.
- Le compteur de requêtes HTTP.
- Le calcul de la durée moyenne.
- La présence des informations attendues dans les logs HTTP.
- La protection des jetons de suivi.
- La journalisation des changements de statut des commandes.

### 7.3. Exécution des tests

Depuis la racine du projet :

```bash
set -a
source .env
set +a
```

Pour exécuter uniquement les tests d'observabilité :

```bash
DATABASE_URL="postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:5433/${POSTGRES_DB}" \
REDIS_URL="redis://localhost:6379" \
python3 -m pytest tests/test_health.py tests/test_observability.py -v
```

Pour exécuter toute la suite :

```bash
DATABASE_URL="postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:5433/${POSTGRES_DB}" \
REDIS_URL="redis://localhost:6379" \
python3 -m pytest -v
```

---

## 8. Limites de l'implémentation

La solution actuelle est volontairement légère et adaptée au périmètre du projet.

Plusieurs limites doivent être prises en compte :

- Les compteurs HTTP sont conservés uniquement en mémoire.
- Ils sont remis à zéro à chaque redémarrage de l'application.
- En cas d'exécution avec plusieurs processus ou plusieurs instances, les compteurs ne sont pas partagés ni agrégés.
- Les métriques ne sont pas persistées dans une base de données.
- Les connexions WebSocket ne sont pas comptabilisées par le middleware HTTP.
- L'endpoint `/metrics` expose des statistiques agrégées et ne possède pas de mécanisme d'authentification dans l'implémentation actuelle.

Pour un environnement de production public, l'accès à `/metrics` devra être évalué et éventuellement restreint.

Des améliorations ultérieures pourraient inclure :
- Une solution de collecte et de stockage persistant des métriques.
- Une intégration avec Prometheus et Grafana.
- Des alertes en cas d'indisponibilité d'un service.
- Une centralisation des logs.
- Une authentification ou une restriction d'accès aux endpoints de supervision.

---

## 9. Fichiers concernés

| Fichier | Rôle |
|---|---|
| `app/main.py` | Healthchecks, middleware HTTP et endpoint `/metrics` |
| `app/order_status.py` | Journalisation des transitions de statut |
| `app/db.py` | Configuration de connexion PostgreSQL |
| `app/config.py` | Configuration du fuseau horaire |
| `app/routers/ws.py` | Utilisation de Redis pour le WebSocket |
| `tests/test_health.py` | Tests de disponibilité des services |
| `tests/test_observability.py` | Tests des logs et des métriques |
| `db/init.sql` | Schéma de la base et historique des statuts |

**Conclusion :** les mécanismes d'observabilité mis en place permettent de contrôler la disponibilité de PostgreSQL et Redis, de suivre les principales opérations de l'application et de consulter des indicateurs simples sur l'activité de Yummy.