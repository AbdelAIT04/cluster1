#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Amorçage automatique du cluster Garage (3 noeuds)
# À lancer une seule fois, juste après "docker compose up -d"
# ---------------------------------------------------------------------------
set -euo pipefail

echo ">> Attente du démarrage des 3 noeuds..."
sleep 5

echo ">> Récupération des IDs de noeuds"
ID1=$(docker exec garage1 /garage node id -q)
ID2=$(docker exec garage2 /garage node id -q)
ID3=$(docker exec garage3 /garage node id -q)

echo "garage1 -> $ID1"
echo "garage2 -> $ID2"
echo "garage3 -> $ID3"

echo ">> Connexion des noeuds entre eux (depuis garage1)"
docker exec garage1 /garage node connect "${ID2}@garage2:3901" || true
docker exec garage1 /garage node connect "${ID3}@garage3:3901" || true

sleep 2

echo ">> Attribution de la topologie (layout) : 1 zone, 3 noeuds, réplication = 3"
docker exec garage1 /garage layout assign -z dc1 -c 1G "${ID1}"
docker exec garage1 /garage layout assign -z dc1 -c 1G "${ID2}"
docker exec garage1 /garage layout assign -z dc1 -c 1G "${ID3}"

echo ">> Application du layout"
docker exec garage1 /garage layout apply --version 1

echo ">> Statut du cluster"
docker exec garage1 /garage status

echo ">> Création du bucket 'demo' et d'une clé d'accès 'ma-cle'"
docker exec garage1 /garage bucket create demo
docker exec garage1 /garage key create ma-cle

echo ">> Attribution des droits lecture/écriture sur 'demo' pour 'ma-cle'"
docker exec garage1 /garage bucket allow --read --write --owner demo --key ma-cle

echo ""
echo "=================================================================="
echo " Cluster prêt. Récupérez la Key ID / Secret Key ci-dessous :"
docker exec garage1 /garage key info ma-cle --show-secret
echo "=================================================================="
echo ""
echo "Configurez ensuite le client mc :"
echo "  mc alias set garage http://localhost:3900 <KEY_ID> <SECRET_KEY>"
