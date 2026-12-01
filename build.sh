#!/usr/bin/env bash
# Script de construcción para Render (PPT 4). Se ejecuta en cada deploy.
# exit on error
set -o errexit

pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate

# Catálogo inicial, administrador (desde variables de entorno) y permisos de Guardian
python manage.py preparar_demo
