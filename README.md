# wplive – Wärmepumpen-Monitor (nur lesend)

Öffentliche Seite unter **https://wplive.sommer-nt.de** mit Live-Flussbild, Verläufen, Warmwasser-Befund, Strom- und Effizienzstatistik.

```
Home Assistant ──(schreibt nur)──► InfluxDB ◄──(liest nur)── Streamlit ◄── nginx ◄── Internet
```

Die Seite hat **keinen Zugang zu Home Assistant**. HA schickt Messwerte mit einem Token, das nur schreiben darf; die App liest mit einem Token, das nur lesen darf. Selbst wenn der Server kompromittiert wird, gibt es keinen Weg zurück in die Haussteuerung.

## Inhalt

| Datei | Zweck |
|---|---|
| `docker-compose.yml` | InfluxDB 2.7 + Streamlit-App |
| `.env.example` | Passwörter/Tokens (als `.env` kopieren) |
| `setup-tokens.sh` | legt Schreib- und Lese-Token an |
| `app/` | Streamlit-App (Flussbild = deine Lovelace-Karte, 1:1) |
| `backfill/` | einmaliger Import der Historie seit 2024 |
| `nginx/wplive.conf` | vhost für wplive.sommer-nt.de |
| `nginx/wplive-ingest.conf` | nur falls der Server außerhalb deines Heimnetzes steht |
| `homeassistant-influxdb.yaml` | Einstellungen für die InfluxDB-Integration in HA |

## Einrichtung

**1. DNS:** CNAME `wplive.sommer-nt.de` → dein nginx-Server.

**2. Ordner auf den Server kopieren, dann:**
```bash
cp .env.example .env          # INFLUX_ADMIN_PASSWORD und INFLUX_ADMIN_TOKEN setzen (lang, zufällig)
#   z. B.  openssl rand -hex 32
docker compose up -d influxdb
./setup-tokens.sh             # zeigt WRITE-Token (für HA) und READ-Token (für die App)
#   READ-Token in .env als INFLUX_READ_TOKEN eintragen
```

**3. Schreibzugriff für Home Assistant freigeben** (in `docker-compose.yml`, Abschnitt `influxdb/ports`):
- Server **im Heimnetz**: `"127.0.0.1:8086:8086"` ersetzen durch `"<LAN-IP-des-Servers>:8086:8086"`.
- Server **im Internet**: so lassen und `nginx/wplive-ingest.conf` aktivieren (HTTPS, nur `/api/v2/write`, nur deine Heim-IP).

Danach `docker compose up -d influxdb`.

**4. Historie importieren** (einmalig):
```bash
source .env
docker compose run --rm -v "$PWD/backfill:/backfill:ro" -e INFLUX_TOKEN="$INFLUX_ADMIN_TOKEN" app python /backfill/backfill.py
```

**5. App starten:**
```bash
docker compose up -d --build app
```

**6. nginx:**
```bash
sudo cp nginx/wplive.conf /etc/nginx/sites-available/
sudo ln -s ../sites-available/wplive.conf /etc/nginx/sites-enabled/
sudo certbot --nginx -d wplive.sommer-nt.de
sudo nginx -t && sudo systemctl reload nginx
```

**7. Home Assistant → InfluxDB** – zusätzlich, an Automationen und Dashboards ändert sich nichts:
- Werte siehe `homeassistant-influxdb.yaml`: Version 2, Host/Port des Servers, Organisation `home`, Bucket `homeassistant`, **WRITE-Token** aus Schritt 2.
- Nur die dort gelisteten 64 Entitäten werden übertragen (`include`).
- Bietet deine HA-Version die Integration unter *Einstellungen → Geräte & Dienste → Integration hinzufügen → InfluxDB* an, dort eintragen; sonst den Block in `configuration.yaml` übernehmen, Token in `secrets.yaml` als `wplive_influx_write_token`, dann HA neu starten.

Nach wenigen Minuten zeigt die Seite Live-Werte. Der Warmwasser-Befund braucht nach dem Start etwa einen Tag eigene Daten; bis dahin nutzt er die importierten 7 Tage.

## Sicherheit
- App-Container: schreibgeschützt, ohne Root, ohne Linux-Capabilities, nur an `127.0.0.1` gebunden.
- nginx: nur GET (plus WebSocket), Rate-Limit, Upload-Endpunkt gesperrt, `noindex`.
- Die App fragt die Datenbank höchstens alle 25 s ab, egal wie viele Besucher – Caching gilt für alle gemeinsam.
- Keine Eingaben außer der Zeitraum-Wahl; nichts aus der URL wird ausgewertet.
- `.env` enthält die Tokens: nicht ins Git, nicht veröffentlichen.

## Speicher
- **Home Assistant:** keine zusätzliche Last auf der Platte; HA schickt nur Änderungen übers Netz. Ist der Server weg, puffert HA kurz im Arbeitsspeicher und verwirft dann.
- **Server:** ca. 0,5 GB pro Jahr, Aufbewahrung 5 Jahre (`DOCKER_INFLUXDB_INIT_RETENTION`).

## Ohne InfluxDB (lokal oder Streamlit Cloud)
Ist kein `INFLUX_READ_TOKEN` gesetzt, zeigt die App automatisch den Datenstand aus `backfill/data` (nicht live).
Streamlit Community Cloud: Entrypoint `app/app.py`.

### Lokal testen
```bash
cd app && pip install -r requirements.txt && WPLIVE_DEMO=1 streamlit run app.py
```
Nutzt die Import-Dateien in `backfill/data`.

## Pflege
- Steckbrief/Einstellungen: unten in `app/app.py` (Tab „Steckbrief“) anpassen, dann `docker compose up -d --build app`.
- Updates: `docker compose pull influxdb && docker compose up -d --build`.
