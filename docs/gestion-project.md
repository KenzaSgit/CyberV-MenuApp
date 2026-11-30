# Gestion de projet — CyberV-MenuApp (Yummy)

## 1. Présentation du projet

### 1.1. Contexte

CyberV-MenuApp, également appelé Yummy, est une application web de gestion des commandes d'un restaurant.

Le projet a pour objectif de numériser le parcours de commande et de faciliter la coordination entre les clients et le personnel du restaurant.

L'application permet notamment :
- Aux clients de consulter le menu et de passer des commandes sans créer de compte.
- De choisir entre une commande sur place et une commande à emporter.
- De suivre l'état de leur commande.
- Au personnel de cuisine de consulter les commandes et de mettre à jour leur état de préparation.
- Au gérant de suivre l'activité du restaurant et de gérer les principales ressources de l'application.

### 1.2. Objectifs

Les principaux objectifs du projet sont :

- Développer une application web fonctionnelle et accessible.
- Mettre en place une architecture backend/frontend organisée.
- Assurer la gestion et la persistance des données avec PostgreSQL.
- Utiliser Redis pour la communication en temps réel via WebSocket et Pub/Sub.
- Conteneuriser les services avec Docker et Docker Compose.
- Automatiser les vérifications et le déploiement avec GitHub Actions.
- Améliorer la qualité, la sécurité et la maintenabilité du code.
- Mettre en place des mécanismes de supervision, de sauvegarde et de documentation.

---

## 2. Organisation de l'équipe

Le projet est réalisé par une équipe de cinq membres.

| Membre | Responsabilités principales |
|---|---|
| Touafek Malak | Réduction du périmètre fonctionnel, configuration Docker, sécurisation des conteneurs et des secrets, vérification de la stack |
| Redjradj Nicette | Écran de cuisine et intégration du pipeline CI/CD |
| Zemmour Sihame | Qualité du code, analyses de sécurité, couverture des tests et sauvegarde/restauration de la base de données |
| Moad Kenza | Règles GitHub, configuration des accès, documentation technique, architecture et préparation de la release |
| Saadi Ameterrahmane | Gestion du GitHub Project Board, observabilité de l'application et documentation de gestion de projet |

Chaque membre est responsable des tâches qui lui sont attribuées et participe à l'intégration collective des modifications.

La répartition des responsabilités permet de travailler en parallèle tout en conservant une organisation commune.

---

## 3. Planification et calendrier

Le travail est organisé en deux principales échéances.

### 3.1. Échéance du 5 décembre 2026

Cette première étape porte principalement sur les éléments DevOps, la gestion de projet et l'organisation du développement.

Les travaux concernés comprennent :

- Configuration du dépôt GitHub et du processus de collaboration.
- Protection de la branche principale.
- Organisation du tableau de suivi des tâches.
- Suppression des fonctionnalités hors périmètre.
- Sécurisation et optimisation de l'environnement Docker.
- Mise en place et validation du pipeline CI/CD.
- Amélioration des contrôles de qualité et de sécurité.
- Automatisation des sauvegardes de la base de données.
- Mise en place des mécanismes d'observabilité.
- Rédaction de la documentation technique et de gestion de projet.

### 3.2. Échéance de janvier 2027

Cette étape est consacrée à la préparation de la démonstration de l'application et à la finalisation de la livraison.

Les travaux prévus comprennent :

- Finalisation des fonctionnalités retenues.
- Validation de l'intégration entre les composants.
- Préparation de la version `v0.4.0`.
- Publication de la GitHub Release.
- Vérification du déploiement de l'application.
- Préparation d'une démonstration du parcours utilisateur.
- Préparation des éléments nécessaires à la soumission du projet.

Les dates précises des activités de janvier sont à confirmer selon le calendrier de l'équipe.

---

## 4. Gestion du périmètre fonctionnel

### 4.1. Périmètre conservé

Pour la version actuelle, l'équipe concentre ses efforts sur les fonctionnalités essentielles au fonctionnement du parcours de commande :

- Consultation du menu.
- Création de commandes sur place ou à emporter.
- Gestion des paiements simulés.
- Suivi des commandes par le client.
- Annulation des commandes lorsque les règles métier l'autorisent.
- Estimation du temps de préparation.
- Gestion des commandes par l'écran de cuisine.
- Administration du restaurant.
- Suivi de l'activité par le gérant.

### 4.2. Fonctionnalités retirées du périmètre

Après réévaluation du périmètre fonctionnel, trois fonctionnalités ont été retirées de la version actuelle :

**La livraison**

Le module de livraison nécessitait une gestion supplémentaire des affectations, de la distribution et du suivi des livraisons. Afin de concentrer le développement sur le parcours de commande principal, cette fonctionnalité a été supprimée.

**La gestion du stock**

La gestion des stocks implique le suivi des quantités disponibles, des mouvements de stock et des règles de mise à jour de la disponibilité des produits. Cette fonctionnalité représente un sous-système supplémentaire qui n'est pas indispensable au fonctionnement du parcours de commande retenu.

**Les avis clients**

Le système d'avis constitue une fonctionnalité complémentaire intervenant après l'expérience de commande. Il a été écarté afin de privilégier les fonctionnalités directement liées à la prise de commande et à son traitement.

Ces décisions permettent de limiter la complexité du projet, de mieux maîtriser les délais et de concentrer les ressources de l'équipe sur les fonctionnalités prioritaires.

### 4.3. Fonctionnalités non encore implémentées

Certaines interfaces restent à développer ou à finaliser dans le périmètre évolutif de l'application :

- Écran de gestion de la salle.
- Interface de caisse.
- Génération et gestion des QR codes des tables.

Les modules concernés ne sont donc pas considérés comme des fonctionnalités finalisées de la version actuelle.

---

## 5. Méthodologie de travail avec Git et GitHub

### 5.1. Organisation des branches

Le développement repose sur une organisation par branches afin d'isoler les modifications et de faciliter leur intégration.

La branche `main` représente la branche principale du projet.

Chaque tâche est réalisée dans une branche dédiée, selon le type de modification :

| Préfixe | Utilisation | Exemple |
|---|---|---|
| `feature/` | Nouvelle fonctionnalité | `feature/observability` |
| `fix/` | Correction d'un problème | `fix/codeql-alerts` |
| `ci/` | Configuration et automatisation CI/CD | `ci/pipeline` |
| `docs/` | Documentation | `docs/project-management` |

Aucun développement ne doit être directement poussé sur `main`.

### 5.2. Conventions de commits

Les commits suivent une convention permettant d'identifier rapidement la nature des modifications.

Les principaux préfixes utilisés sont :

- `feat:` pour l'ajout de fonctionnalités.
- `fix:` pour la correction de problèmes.
- `ci:` pour les modifications liées à l'intégration et au déploiement continus.
- `docs:` pour la documentation.
- `test:` pour les tests.

Les commits doivent être suffisamment petits, explicites et cohérents avec le travail réalisé.

Exemple :

```bash
git commit -m "feat(observability): add healthchecks and metrics"
```

### 5.3. Processus de Pull Request

Toute modification destinée à `main` doit passer par une Pull Request.

Le processus adopté est le suivant :

1. Créer une branche à partir de `main`.
2. Réaliser les modifications correspondant à une tâche identifiée.
3. Effectuer les vérifications locales nécessaires.
4. Publier la branche sur GitHub.
5. Ouvrir une Pull Request vers `main`.
6. Associer la Pull Request à l'Issue correspondante.
7. Faire examiner le code par un autre membre de l'équipe.
8. Corriger les remarques éventuelles.
9. Fusionner la Pull Request après validation.

### 5.4. Protection de la branche principale

Afin de préserver la stabilité du projet, la branche `main` est protégée par des règles de collaboration :

- Pull Request obligatoire.
- Au moins une approbation avant fusion.
- Interdiction des force pushes.
- Exécution des vérifications automatiques requises lorsque celles-ci sont configurées.

Ces règles permettent de limiter les modifications non vérifiées et de conserver un historique de développement traçable.

### 5.5. Gestion des tâches

Le suivi du travail est assuré par GitHub Issues et un GitHub Project Board.

Le tableau utilise les statuts suivants :

- **Backlog** : idées et tâches non encore planifiées.
- **To do** : tâches retenues qui restent à réaliser.
- **In Progress** : tâches en cours de développement.
- **In Review** : tâches soumises à une revue via Pull Request.
- **Done** : tâches terminées et validées.

Chaque Issue précise le travail attendu, le membre responsable, le type de tâche et le milestone associé.

Cette organisation permet de suivre l'avancement de manière collective et de conserver une trace des responsabilités.

---

## 6. Intégration et validation technique

### 6.1. Intégration continue

Le pipeline GitHub Actions automatise les vérifications réalisées lors des Pull Requests et des mises à jour de la branche principale.

Les contrôles comprennent notamment :

- Installation des dépendances nécessaires.
- Vérification de la qualité du code avec Flake8.
- Exécution des tests automatisés avec Pytest.
- Vérification de la configuration Nginx.
- Construction de l'image Docker.
- Analyses de sécurité selon la configuration du dépôt.

### 6.2. Livraison et déploiement continus

Après validation et fusion des modifications, le pipeline assure les opérations de publication et de déploiement prévues.

Les opérations comprennent :

- Construction des images Docker.
- Publication des images sur Docker Hub.
- Utilisation de tags permettant d'identifier les versions.
- Déploiement avec Docker Compose.
- Vérification de l'état des services.
- Contrôle de disponibilité via l'endpoint `/health`.

### 6.3. Tests fonctionnels et techniques

Les tests automatisés sont utilisés pour vérifier le comportement de l'application et réduire les régressions.

Ils couvrent notamment :

- Authentification et gestion des rôles.
- Gestion des commandes.
- Transitions des statuts.
- Suivi client et estimation du temps de préparation.
- Fonctionnement de l'écran de cuisine.
- Communication WebSocket et Redis.
- Disponibilité des services.
- Journalisation et métriques.

Les vérifications locales complètent les contrôles automatisés du pipeline.

---

## 7. Gestion des risques

| Risque identifié | Impact potentiel | Mesure préventive ou corrective |
|---|---|---|
| Conflits lors de l'intégration des branches | Retards et régressions | Travail sur des branches indépendantes, synchronisation avec `main` et revue des Pull Requests |
| Modification simultanée de fichiers partagés | Conflits de fusion ou écrasement de modifications | Coordination entre les membres avant de modifier les fichiers sensibles |
| Fuite de secrets dans le dépôt ou les images Docker | Compromission des accès et des données | Utilisation de variables d'environnement, de secrets GitHub et vérification des images |
| Indisponibilité de PostgreSQL ou Redis | Dysfonctionnement de certaines fonctionnalités | Healthchecks et journalisation des erreurs |
| Régression après intégration | Dégradation des fonctionnalités existantes | Exécution des tests automatisés avant et après fusion |
| Perte de données | Indisponibilité des informations du restaurant | Sauvegardes automatisées et vérification des procédures de restauration |
| Échec du pipeline CI/CD | Retard dans l'intégration ou la livraison | Analyse des logs GitHub Actions et correction des contrôles défaillants |
| Dépassement des délais | Livraison incomplète | Priorisation des fonctionnalités essentielles et réduction du périmètre |
| Dépendance à des services externes ou à Docker Hub | Difficulté de déploiement | Vérification des images et préparation d'une procédure de déploiement documentée |

---

## 8. Communication et coordination de l'équipe

La collaboration repose principalement sur GitHub.

Les Issues permettent de préciser les tâches et leurs responsables.

Les Pull Requests facilitent les échanges techniques et la validation des changements.

Les membres doivent signaler les modifications susceptibles d'affecter les composants partagés, notamment :

- `app/main.py`
- `app/order_status.py`
- La configuration Docker.
- Les workflows GitHub Actions.
- La configuration de la base de données.

En cas de dépendance entre deux tâches, l'intégration doit respecter l'ordre de fusion défini collectivement afin de limiter les conflits.

---

## 9. Livraison et traçabilité

La traçabilité du projet repose sur plusieurs éléments complémentaires :

- Issues décrivant les tâches.
- Milestones indiquant les échéances.
- Branches dédiées aux modifications.
- Commits conventionnels.
- Pull Requests et approbations.
- Résultats des tests et des workflows CI/CD.
- GitHub Releases et versions publiées.

Cette organisation permet de retracer les contributions, les décisions techniques et l'évolution du projet depuis les premières modifications jusqu'à sa livraison.

La validation finale repose sur le bon fonctionnement des fonctionnalités retenues, la réussite des contrôles automatisés, la disponibilité de la stack Docker et la possibilité de présenter le parcours de commande.

---

## 10. Conclusion

La gestion du projet CyberV-MenuApp repose sur une organisation collaborative, une répartition claire des responsabilités et un processus de développement contrôlé par Git et GitHub.

L'utilisation des Issues, des milestones, des Pull Requests et du pipeline CI/CD permet d'améliorer la coordination, la qualité du code et la traçabilité des contributions.

La réduction du périmètre fonctionnel et la priorisation des tâches permettent à l'équipe de concentrer ses efforts sur une version cohérente, testable et démontrable de l'application Yummy.
