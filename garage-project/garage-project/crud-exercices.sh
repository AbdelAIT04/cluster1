#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Exercice 2 : CRUD sur Garage (API S3) via le client "mc" (MinIO Client)
# Pré-requis : avoir lancé setup-cluster.sh et configuré l'alias "garage"
#   mc alias set garage http://localhost:3900 <KEY_ID> <SECRET_KEY>
# ---------------------------------------------------------------------------
set -euo pipefail

echo ">> 1. Création d'un bucket 'exercices' et copie d'un fichier local"
mc mb garage/exercices
mc cp fichier_local.txt garage/exercices/

echo ">> 2. Liste des objets du bucket 'exercices'"
mc ls garage/exercices

echo ">> 3. Suppression du fichier copié"
mc rm garage/exercices/fichier_local.txt

echo ">> 4. Suppression du bucket 'exercices'"
mc rb garage/exercices

echo ">> 5. Copie récursive d'une arborescence locale"
mc mb garage/exercices
mc cp --recursive repertoire_local/ garage/exercices/repertoire_local/
mc ls --recursive garage/exercices

echo ">> 6. Déplacement d'un fichier vers un bucket 'backup'"
mc cp fichier_local.txt garage/exercices/fichier_local.txt
mc mb garage/backup
mc mv garage/exercices/fichier_local.txt garage/backup/fichier_local.txt

echo ">> 7. Lecture d'un fichier"
mc cat garage/backup/fichier_local.txt

echo ">> 8. Répertoires imbriqués (préfixes de clés)"
mc cp fichier_local.txt garage/exercices/repertoire1/repertoire2/repertoire3/fichier.txt

echo ">> 9. Permissions (ACL par clé, pas de chmod Unix sur S3)"
echo "   -> voir setup-cluster.sh / 'garage bucket allow|deny'"

echo ">> 10. Espace utilisé par le bucket"
mc du garage/exercices

echo ">> 11. Suppression récursive du bucket 'exercices'"
mc rm --recursive --force garage/exercices

echo ">> 12. Export d'un fichier vers le système local"
mkdir -p ./export
mc cp garage/backup/fichier_local.txt ./export/fichier_local.txt
cat ./export/fichier_local.txt

echo ""
echo "Terminé. Buckets restants :"
mc ls garage
