@echo off
rem Opent het bestand .env van deze map in Kladblok, zodat Peter een nieuwe
rem GitHub-sleutel kan plakken achter GITHUB_TOKEN= . Daarna opslaan (Ctrl+S)
rem en Kladblok sluiten. Gebruikt bij het vervangen van de sleutel (3-12-2026).
rem "start" zorgt dat dit zwarte venster meteen dichtgaat en Kladblok voorop komt.
start "" notepad "%~dp0.env"
