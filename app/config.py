"""Konfiguration wplive – welche Entitäten gelesen werden.

Alle IDs sind volle Home-Assistant-Entity-IDs. In InfluxDB speichert HA die
Objekt-ID (ohne Domain) im Tag ``entity_id`` und die Domain im Tag ``domain``.
"""
import os

INFLUX_URL = os.environ.get("INFLUX_URL", "http://influxdb:8086")
INFLUX_ORG = os.environ.get("INFLUX_ORG", "home")
INFLUX_BUCKET = os.environ.get("INFLUX_BUCKET", "homeassistant")
INFLUX_TOKEN = os.environ.get("INFLUX_READ_TOKEN", "")
DEMO = os.environ.get("WPLIVE_DEMO", "0") == "1" or not INFLUX_TOKEN   # ohne Lese-Token: Datenstand aus backfill/data
TZ = "Europe/Berlin"

ENERGY = "sensor.energiemeter_warmepumpe_total_active_energy"
DAILY_IDS = [
    ENERGY,
    "sensor.stiebel_eltron_isg_produced_heating_total",
    "sensor.stiebel_eltron_isg_consumed_heating_total",
    "sensor.stiebel_eltron_isg_produced_water_heating_total",
    "sensor.stiebel_eltron_isg_consumed_water_heating_total",
]
# Plausibilitätsgrenzen pro Tag (Zählersprünge des ISG herausfiltern)
DAILY_MAX = {ENERGY: 80, "produced": 150, "consumed": 60}

COMPRESSOR = "binary_sensor.stiebel_eltron_isg_compressor"
DHW_MODE = "binary_sensor.stiebel_eltron_isg_is_heating_boiler"
WATER = "sensor.stiebel_eltron_isg_actual_temperature_water"

# Verlaufsdiagramm: (Entity, Name, Farbe, Achse)
SERIES = [
    ("sensor.stiebel_eltron_isg_outdoor_temperature", "Außen", "#42a5f5", "t"),
    ("sensor.stiebel_eltron_isg_flow_temperature", "Vorlauf WP", "#ff7043", "t"),
    ("sensor.stiebel_eltron_isg_return_temperature_wp1", "Rücklauf WP", "#5c6bc0", "t"),
    ("sensor.esp8266_fbh_vorlauf_hk1", "FBH Vorlauf", "#f9a825", "t"),
    ("sensor.esp8266_fbh_rucklauf_hk1", "FBH Rücklauf", "#4dd0e1", "t"),
    ("sensor.stiebel_eltron_isg_actual_temperature_hk_1", "Puffer Ist", "#26a69a", "t"),
    ("sensor.stiebel_eltron_isg_target_temperature_hk_1", "Puffer Soll", "#ab47bc", "t"),
    ("sensor.stiebel_eltron_isg_actual_temperature_water", "Warmwasser", "#66bb6a", "t"),
    ("sensor.stiebel_eltron_isg_actual_temperature_fek", "FEK (Flur EG)", "#90a4ae", "t"),
    ("sensor.energiemeter_warmepumpe_total_active_power", "Leistung WP", "#ffb300", "p"),
]

# Alles, was das Flussbild braucht (aus WP_DEFAULTS der Karte)
FLOW_IDS = [
    "sensor.energiemeter_warmepumpe_total_active_power", "sensor.stiebel_eltron_isg_outdoor_temperature",
    "binary_sensor.stiebel_eltron_isg_compressor", "binary_sensor.stiebel_eltron_isg_is_heating",
    "binary_sensor.stiebel_eltron_isg_is_heating_boiler", "binary_sensor.stiebel_eltron_isg_evaporator_defrost",
    "binary_sensor.stiebel_eltron_isg_nhz_stages_running", "binary_sensor.stiebel_eltron_isg_error_status",
    "sensor.stiebel_eltron_isg_active_error", "sensor.stiebel_eltron_isg_high_pressure_wp1",
    "sensor.stiebel_eltron_isg_low_pressure_wp1", "sensor.stiebel_eltron_isg_hot_gas_temperature_wp1",
    "sensor.stiebel_eltron_isg_flow_temperature_wp", "sensor.stiebel_eltron_isg_return_temperature_wp1",
    "sensor.stiebel_eltron_isg_actual_temperature_water", "sensor.stiebel_eltron_isg_target_temperature_water",
    "sensor.stiebel_eltron_isg_actual_temperature_buffer", "sensor.stiebel_eltron_isg_target_temperature_buffer",
    "binary_sensor.stiebel_eltron_isg_pump_hk1", "sensor.stiebel_eltron_isg_actual_temperature_hk_1",
    "sensor.stiebel_eltron_isg_target_temperature_hk_1", "sensor.esp8266_fbh_vorlauf_hk1",
    "sensor.esp8266_fbh_rucklauf_hk1", "sensor.stiebel_eltron_isg_volume_stream",
    "sensor.stiebel_eltron_isg_heater_pressure", "sensor.stiebel_eltron_isg_sg_ready_state",
    "sensor.stiebel_eltron_isg_actual_temperature_fek", "sensor.stiebel_eltron_isg_target_temperature_fek",
    "sensor.stiebel_eltron_isg_flow_temperature_wp1", "sensor.stiebel_eltron_isg_volume_stream_wp1",
    "sensor.stiebel_eltron_isg_produced_heating_total", "sensor.stiebel_eltron_isg_produced_water_heating_total",
    "sensor.stiebel_eltron_isg_consumed_heating_total", "sensor.stiebel_eltron_isg_consumed_water_heating_total",
    "sensor.stiebel_eltron_isg_produced_heating_today", "sensor.stiebel_eltron_isg_produced_water_heating_today",
    "sensor.stiebel_eltron_isg_consumed_heating_today", "sensor.stiebel_eltron_isg_consumed_water_heating_today",
    ENERGY,
    "climate.hmip_access_point_bad", "binary_sensor.ventil_bad",
    "climate.hmip_access_point_fritz_und_tom", "binary_sensor.ventil_fritz_und_tom",
    "climate.hmip_access_point_bruno", "binary_sensor.ventil_bruno",
    "climate.hmip_access_point_schlafen", "binary_sensor.ventil_schlafen",
    "climate.hmip_access_point_flur_dg", "binary_sensor.ventil_flur_dg",
    "climate.hmip_access_point_wohnzimmer", "binary_sensor.ventil_wohnzimmer",
    "climate.hmip_access_point_kuchenstudio", "binary_sensor.ventil_kuche",
    "climate.hmip_access_point_flur", "binary_sensor.ventil_flur",
    "climate.hmip_access_point_gaste_wc", "binary_sensor.ventil_gaste_wc",
    "climate.hmip_access_point_buro", "binary_sensor.ventil_buro",
    "climate.hmip_access_point_keller", "binary_sensor.ventil_keller",
    "climate.kellerbad_hmip_access_point_kellerbad", "binary_sensor.ventil_kellerbad",
]

ALL_IDS = sorted(set(FLOW_IDS + DAILY_IDS + [s[0] for s in SERIES]))
