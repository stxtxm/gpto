#!/bin/bash
set -e

# Nettoyer les locks X11 et Chrome d'une précédente exécution
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99
rm -f /app/chrome_profile/SingletonLock /app/chrome_profile/SingletonSocket

# Nettoyer les fichiers de session Chrome pour éviter la restauration d'anciens onglets
rm -f /app/chrome_profile/Current\ Session /app/chrome_profile/Current\ Tabs
rm -f /app/chrome_profile/Last\ Session /app/chrome_profile/Last\ Tabs
rm -f /app/chrome_profile/Last\ Active\ Contender
rm -f /app/chrome_profile/Session\ Stats

pkill -f "chrome.*--user-data-dir=/app/chrome_profile" 2>/dev/null || true

# Démarrer Xvfb
Xvfb :99 -screen 0 1920x1080x24 &
sleep 2

# Démarrer x11vnc
x11vnc -display :99 -forever -nopw -rfbport 5900 &
sleep 1

# Démarrer noVNC (websockify)
websockify --web /usr/share/novnc 6080 localhost:5900 &
sleep 1

# Lancer l'API server
exec /venv/bin/python -m src.main serve
