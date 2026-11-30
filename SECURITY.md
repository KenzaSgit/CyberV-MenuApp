# Politique de sécurité

## Signaler une faille

Merci de **ne pas** publier une faille de sécurité dans une issue publique.

- Utilisez le signalement privé de GitHub : onglet **Security → Advisories → Report a vulnerability**.
- Ou contactez directement un membre de l'équipe CyberV sur Discord.

Nous répondons dès que possible et corrigeons les failles confirmées avant de les rendre publiques.

## Ce qui est surveillé automatiquement

- **CodeQL** analyse le code à chaque modification de `main`.
- **Dependabot** signale les dépendances vulnérables et propose les mises à jour.
- Aucun mot de passe ni secret n'est commité : ils viennent du fichier `.env` (ignoré par Git) ou des secrets GitHub.
