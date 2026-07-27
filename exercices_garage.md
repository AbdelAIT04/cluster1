# Exercice 1 : Lancer un cluster Garage et étudier le SPOF

## Contexte

Contrairement à Hadoop (où le NameNode est un **SPOF** — Single Point Of Failure — dans une architecture Single Node), **Garage** est conçu nativement comme un système **distribué et pair-à-pair** (peer-to-peer). Chaque nœud est identique (pas de "master"), et les données sont **répliquées** entre plusieurs nœuds selon un facteur de réplication configurable. Cet exercice permet de comparer les deux approches.

## Énoncé

1. Lancer un cluster Garage à l'aide d'un `docker-compose` (3 nœuds, pour bénéficier de la réplication).
2. Vérifier la santé du cluster via l'interface d'administration et/ou la commande `garage status`.
3. Arrêter un nœud et observer ce qui se passe côté cluster (lecture/écriture toujours possibles ?).
4. Conclusion sur le SPOF et la haute disponibilité.

## Correction

### 1. docker-compose.yml (cluster à 3 nœuds)

```yaml
version: "3.8"

services:
  garage1:
    image: dxflrs/garage:v1.0.1
    container_name: garage1
    volumes:
      - ./garage1.toml:/etc/garage.toml
      - garage1_meta:/var/lib/garage/meta
      - garage1_data:/var/lib/garage/data
    ports:
      - "3900:3900"   # S3 API
      - "3901:3901"   # RPC
      - "3903:3903"   # Admin API
    restart: unless-stopped

  garage2:
    image: dxflrs/garage:v1.0.1
    container_name: garage2
    volumes:
      - ./garage2.toml:/etc/garage.toml
      - garage2_meta:/var/lib/garage/meta
      - garage2_data:/var/lib/garage/data
    ports:
      - "3910:3900"
      - "3911:3901"
      - "3913:3903"
    restart: unless-stopped

  garage3:
    image: dxflrs/garage:v1.0.1
    container_name: garage3
    volumes:
      - ./garage3.toml:/etc/garage.toml
      - garage3_meta:/var/lib/garage/meta
      - garage3_data:/var/lib/garage/data
    ports:
      - "3920:3900"
      - "3921:3901"
      - "3923:3903"
    restart: unless-stopped

volumes:
  garage1_meta:
  garage1_data:
  garage2_meta:
  garage2_data:
  garage3_meta:
  garage3_data:
```

### 2. garageX.toml (même trame pour les 3 nœuds, `rpc_secret` identique)

```toml
metadata_dir = "/var/lib/garage/meta"
data_dir = "/var/lib/garage/data"
db_engine = "sqlite"

replication_factor = 3

rpc_bind_addr = "0.0.0.0:3901"
rpc_public_addr = "garage1:3901"   # à adapter par nœud (garage2, garage3)
rpc_secret = "un_secret_partage_identique_sur_les_3_noeuds"

[s3_api]
s3_region = "garage"
api_bind_addr = "0.0.0.0:3900"
root_domain = ".s3.garage.localhost"

[s3_web]
bind_addr = "0.0.0.0:3902"
root_domain = ".web.garage.localhost"

[admin]
api_bind_addr = "0.0.0.0:3903"
```

### 3. Démarrage et connexion des nœuds

```bash
docker compose up -d

# Récupérer l'ID de chaque nœud
docker exec -ti garage1 /garage node id
docker exec -ti garage2 /garage node id
docker exec -ti garage3 /garage node id

# Connecter les nœuds entre eux (depuis garage1 par ex.)
docker exec -ti garage1 /garage node connect <ID_garage2>@garage2:3901
docker exec -ti garage1 /garage node connect <ID_garage3>@garage3:3901
```

### 4. Vérification de la santé du cluster

```bash
docker exec -ti garage1 /garage status
```

Interprétation attendue :

* Les 3 nœuds apparaissent en **HEALTHY**.
* Aucun nœud n'est "maître" : chaque nœud peut recevoir les requêtes S3 API, contrairement au NameNode Hadoop.

Configuration de la topologie (layout) :

```bash
docker exec -ti garage1 /garage layout assign -z dc1 -c 1G <ID_garage1>
docker exec -ti garage1 /garage layout assign -z dc1 -c 1G <ID_garage2>
docker exec -ti garage1 /garage layout assign -z dc1 -c 1G <ID_garage3>
docker exec -ti garage1 /garage layout apply --version 1
```

On peut aussi consulter l'**API Admin** : `http://localhost:3903/health` ou `http://localhost:3903/metrics`.

### 5. Arrêt d'un nœud → test du SPOF

```bash
docker stop garage2
```

Puis, depuis un nœud restant :

```bash
docker exec -ti garage1 /garage status
```

Observation :

* `garage2` apparaît en **DOWN**, mais le cluster reste **opérationnel**.
* Les opérations de lecture/écriture S3 continuent de fonctionner via `garage1` ou `garage3` (le quorum de réplication — 2 nœuds sur 3 — est toujours atteint).

### 6. Conclusion

| Critère | Hadoop (Single Node) | Garage (cluster 3 nœuds) |
|---|---|---|
| Composant critique | NameNode (métadonnées) | Aucun (pair-à-pair) |
| Panne d'1 nœud | Cluster HDFS inutilisable | Cluster reste disponible |
| Réplication | DataNode uniquement, pas les métadonnées | Données ET métadonnées répliquées |
| SPOF | **Oui** (NameNode) | **Non**, si réplication ≥ 3 et quorum respecté |

➡️ Garage illustre concrètement le principe de **haute disponibilité (HA)** par conception : la tolérance aux pannes n'est pas une option ajoutée après coup, elle fait partie de l'architecture distribuée.

---

# Exercice 2 : CRUD sur un cluster Garage (API S3)

> 💡 Garage expose une API compatible S3. On utilise le client `mc` (MinIO Client) ou `aws s3` en CLI.
>
> * `mc alias set garage http://localhost:3900 ACCESS_KEY SECRET_KEY` : configure l'accès
> * `mc mb garage/bucket` : crée un bucket (équivalent `mkdir`)
> * `mc cp fichier garage/bucket/` : copie un fichier local vers Garage
> * `mc ls garage/bucket` : liste le contenu
> * `mc rm garage/bucket/fichier` : supprime un objet
> * `mc cat garage/bucket/fichier` : affiche le contenu

## Préparation : création des clés d'accès

```bash
docker exec -ti garage1 /garage bucket create demo
docker exec -ti garage1 /garage key create ma-cle
docker exec -ti garage1 /garage bucket allow --read --write --owner demo --key ma-cle
```

Récupérer `Key ID` et `Secret key` affichés, puis configurer le client :

```bash
mc alias set garage http://localhost:3900 <KEY_ID> <SECRET_KEY>
```

## Énoncé et correction

### 1. Création de "répertoires" (buckets) et copie de fichiers

```bash
mc mb garage/exercices
mc cp fichier_local.txt garage/exercices/
```

### 2. Liste des fichiers

```bash
mc ls garage/exercices
```

### 3. Suppression de fichiers

```bash
mc rm garage/exercices/fichier_local.txt
```

### 4. Suppression du bucket

```bash
mc rb garage/exercices
```

### 5. Copie récursive d'une arborescence

```bash
mc mb garage/exercices
mc cp --recursive repertoire_local/ garage/exercices/
```

### 6. Déplacement de fichiers

```bash
mc mb garage/backup
mc mv garage/exercices/fichier_local.txt garage/backup/
```

*(Garage/S3 n'a pas de vrai "move" atomique côté serveur pour un simple objet ; `mc mv` fait un copy + delete en interne.)*

### 7. Lecture de fichiers

```bash
mc cat garage/exercices/fichier_local.txt
```

### 8. "Répertoires" imbriqués

S3 n'a pas de vraie hiérarchie de dossiers : on simule via des préfixes de clés.

```bash
mc cp fichier.txt garage/exercices/repertoire1/repertoire2/repertoire3/fichier.txt
```

### 9. Gestion des permissions (pas de `chmod`, mais des ACL/policies par clé)

```bash
docker exec -ti garage1 /garage bucket allow --read --owner exercices --key une-autre-cle
docker exec -ti garage1 /garage bucket deny --write --owner exercices --key une-autre-cle
```

### 10. Espace utilisé

```bash
mc du garage/exercices
# ou, côté administration du cluster :
docker exec -ti garage1 /garage stats
```

### 11. Suppression récursive

```bash
mc rm --recursive --force garage/exercices
```

### 12. Export vers le système local

```bash
mc cp garage/exercices/fichier_local.txt /chemin/local/
```

---

## Équivalence avec `aws-cli` (option alternative)

```bash
aws --endpoint-url http://localhost:3900 s3 mb s3://exercices
aws --endpoint-url http://localhost:3900 s3 cp fichier_local.txt s3://exercices/
aws --endpoint-url http://localhost:3900 s3 ls s3://exercices/
aws --endpoint-url http://localhost:3900 s3 rm s3://exercices/fichier_local.txt
aws --endpoint-url http://localhost:3900 s3 sync repertoire_local/ s3://exercices/
```
