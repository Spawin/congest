# Application de gestion de congés

## Démarrage rapide

Prérequis : Docker avec Docker Compose.

```bash
docker compose up --build
```

Puis ouvrir **http://localhost:8080**. Au premier lancement, le backend applique les migrations et crée
les données de démonstration (commande idempotente).

| Adresse | Contenu |
|---|---|
| http://localhost:8080 | Application |
| http://localhost:8080/api/docs/ | Documentation interactive de l'API (Swagger) |
| http://localhost:8080/admin/ | Administration Django (compte `admin`) |

Raccourcis : `make up`, `make test`, `make lint`, `make reset` (supprime la base).

### Comptes de test

Mot de passe commun : **`Demo1234!`** (modifiable avec la variable `DEMO_PASSWORD`).

| Identifiant | Rôle | Service |
|---|---|---|
| `agent1`, `agent2`, `agent3` | Agent | Comptabilité |
| `chef.compta` | Chef de service | Comptabilité |
| `agent4` | Agent | Informatique |
| `chef.info` | Chef de service | Informatique |
| `rh1` | Gestionnaire RH, chef du service RH | Ressources humaines |
| `rh2` | Gestionnaire RH | Ressources humaines |
| `admin` | Superutilisateur technique (administration Django) | aucun |

Chaque compte est aussi un agent et peut déposer ses propres demandes.

### Scénarios à tester

1. **Circuit complet** : `agent1` dépose un congé annuel, `chef.compta` le valide, puis `rh1` donne l'accord final.
2. **Continuité du service** : la Comptabilité compte 4 personnes, donc au plus 2 absents le même jour.
   `agent1` et `agent2` posent la même date et sont validés ; la validation de la demande d'`agent3`
   sur cette date est refusée.
3. **Personne ne valide sa propre demande** : une demande de `rh2` ne peut être validée que par `rh1`,
   et inversement.
4. **Demande d'un chef** : celle de `chef.compta` arrive directement chez les RH.
5. **Intérim** : `chef.compta` désigne `agent1` depuis la page Intérim ; `agent1` peut alors valider
   les demandes du service, sauf la sienne.
6. **Interruption** : `agent4` dépose une permission exceptionnelle qui commence aujourd'hui,
   `chef.info` puis `rh1` la valident, et `rh1` peut ensuite l'interrompre (retour anticipé).

## Fonctionnalités

| Rôle | Fonctionnalités |
|---|---|
| Tous (chacun est aussi agent) | Connexion, soldes (report, annuel, exceptionnel, en attente), dépôt avec aperçu des jours décomptés, suivi, historique, annulation avant le début |
| Chef de service | Demandes du service à valider ou refuser, planning mensuel des absences avec compteur, désignation d'un intérimaire |
| Intérimaire | Mêmes validations que le chef pendant la période d'intérim |
| Gestionnaire RH | Accord final, refus motivé, interruption d'un congé commencé, planning de tous les services |

## Architecture

```mermaid
flowchart LR
    U[Navigateur] -->|:8080| N[frontend<br/>nginx + Vue 3]
    N -->|/api /admin /static /health| G[backend<br/>Django 5.2 + DRF]
    G --> P[(PostgreSQL 16)]
```

```
gestion-conges/
├── compose.yaml            # db + backend + frontend : une seule commande
├── Makefile
├── docs/workflows.md       # tous les diagrammes de workflow
├── backend/
│   ├── config/             # settings, urls, wsgi (configuration uniquement)
│   ├── accounts/           # User, Department (service), Delegation (intérim), auth API, seed_demo
│   └── leaves/
│       ├── models.py       # LeaveRequest (machine à états), OpeningBalance
│       ├── policy.py       # paramètres de la politique (25 j, 10 j, 31 mars, 5 jours)
│       ├── rules.py        # permissions objet (package rules)
│       ├── services/       # logique métier : calendar, balance, submission, approval, delegation, queries
│       ├── api/            # sérialisation et vues HTTP (aucune règle métier)
│       └── tests/
└── frontend/
    ├── nginx.conf          # sert la SPA et relaie l'API : même origine
    └── src/                # Vue 3 : vues, client API, authentification
```

Toutes les quantités sont stockées en **demi-journées entières** (2,5 jours = 5), ce qui évite les
erreurs d'arrondi. Les soldes ne sont **jamais stockés** : ils sont recalculés à partir des demandes,
ce qui supprime toute désynchronisation.

## Règles de gestion et leur mise en œuvre

| Règle | Implémentation | Tests |
|---|---|---|

Les diagrammes de chaque workflow sont dans **[docs/workflows.md](docs/workflows.md)**.

```mermaid
stateDiagram-v2
    [*] --> pending_head : agent
    [*] --> pending_hr : chef de service ou RH
    pending_head --> pending_hr : chef ou intérimaire
    pending_hr --> approved : RH (pas le demandeur)
    pending_head --> rejected : refus motivé
    pending_hr --> rejected : refus motivé
    pending_head --> cancelled : demandeur, avant le début
    pending_hr --> cancelled : demandeur, avant le début
    approved --> cancelled : demandeur, avant le début
    approved --> interrupted : RH, retour anticipé
```

## API

## Sécurité

## Hypothèses retenues

1. **Jours fériés** : non gérés ; seuls le samedi et le dimanche sont exclus.
2. **Délai de 5 jours ouvrés** : le premier jour du congé annuel doit être au moins le 5ᵉ jour ouvré
   après la date de dépôt (dépôt un lundi, début possible le lundi suivant).
3. **Demi-journées** : `start_part` désigne la première demi-journée d'absence, `end_part` la dernière.
   Un matin et un après-midi du même jour ne se chevauchent pas.

## Tests

Partiellement fait (15)...

```bash
docker compose run --rm --entrypoint "" backend pytest
```

## Pistes d'évolution

- Rendre le site disponible en d'autres langues.
- Calendrier des jours fériés paramétrable.
- Notifications (courriel) à chaque transition.
- Pagination des listes et export du planning.
- Tests de bout en bout du frontend (Playwright).
- Purger le code pour enlever le reste des codes morts ou inutilisé.
- Améliorer le rendu du frontend.
- Meilleur documentation.

## Note

J'ai réutiliser des portions de code provenants d'autre applications que j'ai eu à mettre en place.
