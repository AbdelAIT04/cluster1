# Projet Garage — Cluster, SPOF & Haute Disponibilité

Ce projet contient tout le nécessaire pour reproduire les deux exercices
(remplaçant Hadoop par **Garage**, système de stockage objet distribué
compatible S3) :

- **Exercice 1** : lancer un cluster Garage à 3 noeuds, vérifier sa santé,
  couper un noeud et observer l'absence de SPOF.
- **Exercice 2** : CRUD complet (créer, lister, lire, déplacer, supprimer...)
  via l'API S3 de Garage.

## Arborescence du projet

```
garage-project/
├── docker-compose.yml        # Cluster à 3 noeuds Garage
├── config/
│   ├── garage1.toml
│   ├── garage2.toml
│   └── garage3.toml
├── setup-cluster.sh          # Amorçage automatique du cluster (Exercice 1)
├── crud-exercices.sh         # Toutes les commandes CRUD (Exercice 2)
├── fichier_local.txt         # Fichier de test
├── repertoire_local/         # Arborescence de test (copie récursive)
│   ├── sous_dossier1/
│   │   ├── fichierA.txt
│   │   └── fichierB.txt
│   └── sous_dossier2/
│       └── fichierC.txt
└── README.md                 # Ce fichier
```

## Pré-requis

- Docker + Docker Compose
- Le client `mc` (MinIO Client) installé localement :
  ```bash
  curl https://dl.min.io/client/mc/release/linux-amd64/mc -o mc
  chmod +x mc
  sudo mv mc /usr/local/bin/
  ```
  (ou `brew install minio/stable/mc` sur macOS)

## Étape 1 — Lancer le cluster

```bash
cd garage-project
docker compose up -d
docker ps   # vérifier que garage1, garage2, garage3 sont "Up"
```

## Étape 2 — Amorcer le cluster (connexion des noeuds + layout)

```bash
./setup-cluster.sh
```

Ce script :
1. récupère l'ID de chaque noeud,
2. connecte les 3 noeuds entre eux,
3. définit la topologie (layout) avec un facteur de réplication de 3,
4. crée un bucket `demo` et une clé d'accès `ma-cle`,
5. affiche la **Key ID** et la **Secret Key** à utiliser.

## Étape 3 — Vérifier la santé du cluster (Exercice 1, question 2)

```bash
docker exec -ti garage1 /garage status
```

Ou via l'API Admin : `curl http://localhost:3903/health`

Vous devez voir les 3 noeuds en statut **HEALTHY**, sans notion de "maître".

## Étape 4 — Tester le SPOF (Exercice 1, question 3)

```bash
docker stop garage2
docker exec -ti garage1 /garage status
```

➡️ `garage2` apparaît en `DOWN`, mais le cluster reste opérationnel : les
opérations S3 (lecture/écriture) continuent de fonctionner via `garage1` et
`garage3`, car le quorum (2 noeuds sur 3) est toujours atteint.

Pour redémarrer le noeud :
```bash
docker start garage2
```

### Conclusion (Exercice 1)

| Critère | Hadoop (Single Node) | Garage (cluster 3 noeuds) |
|---|---|---|
| Composant critique | NameNode (métadonnées) | Aucun (pair-à-pair) |
| Panne d'1 noeud | Cluster HDFS inutilisable | Cluster reste disponible |
| Réplication | DataNode uniquement | Données ET métadonnées répliquées |
| SPOF | **Oui** | **Non** (si RF ≥ 3 et quorum respecté) |

## Étape 5 — Configurer le client `mc`

Récupérez la Key ID / Secret Key affichées par `setup-cluster.sh`, puis :

```bash
mc alias set garage http://localhost:3900 <KEY_ID> <SECRET_KEY>
mc ls garage   # doit afficher le bucket "demo"
```

## Étape 6 — Exécuter le CRUD complet (Exercice 2)

```bash
./crud-exercices.sh
```

Ce script exécute dans l'ordre les 12 points de l'énoncé : création de
bucket, copie, listing, suppression de fichier, suppression de bucket, copie
récursive, déplacement, lecture, "répertoires" imbriqués, permissions,
espace utilisé, suppression récursive, export local.

### Détail des commandes (si vous préférez les exécuter à la main)

```bash
# 1. Création + copie
mc mb garage/exercices
mc cp fichier_local.txt garage/exercices/

# 2. Liste
mc ls garage/exercices

# 3. Suppression de fichier
mc rm garage/exercices/fichier_local.txt

# 4. Suppression de bucket
mc rb garage/exercices

# 5. Copie récursive
mc mb garage/exercices
mc cp --recursive repertoire_local/ garage/exercices/repertoire_local/

# 6. Déplacement
mc mb garage/backup
mc mv garage/exercices/fichier_local.txt garage/backup/

# 7. Lecture
mc cat garage/backup/fichier_local.txt

# 8. Répertoires imbriqués (préfixes de clés S3)
mc cp fichier_local.txt garage/exercices/repertoire1/repertoire2/repertoire3/fichier.txt

# 9. Permissions (ACL par clé)
docker exec -ti garage1 /garage bucket allow --read --owner exercices --key une-autre-cle
docker exec -ti garage1 /garage bucket deny --write --owner exercices --key une-autre-cle

# 10. Espace utilisé
mc du garage/exercices

# 11. Suppression récursive
mc rm --recursive --force garage/exercices

# 12. Export vers le local
mc cp garage/backup/fichier_local.txt /chemin/local/
```

## Nettoyage

```bash
docker compose down -v   # supprime aussi les volumes (données)
```
