import os
import pandas as pd
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from dotenv import load_dotenv
from datetime import datetime

# ==============================
# Cargar variables desde .env
# ==============================
load_dotenv()
SLACK_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")

if not SLACK_TOKEN:
    raise ValueError("❌ No se encontró SLACK_BOT_TOKEN en el archivo .env")

# ==============================
# Configuración
# ==============================
CARPETA = "./archivos"             # Carpeta donde están los archivos con correos
NOMBRE_CANAL = "club_programacion_competitiva"  # Nombre del canal privado a gestionar

client = WebClient(token=SLACK_TOKEN)

# ==============================
# Funciones auxiliares
# ==============================
def leer_archivo(path):
    try:
        if path.endswith(".csv"):
            return pd.read_csv(path)
        elif path.endswith(".xls") or path.endswith(".xlsx"):
            return pd.read_excel(path)
        else:
            return pd.DataFrame()
    except Exception as e:
        print(f"❌ Error leyendo {path}: {e}")
        return pd.DataFrame()

def crear_o_recuperar_canal(nombre):
    """Crea el canal si no existe. Si ya existe, devuelve el ID"""
    try:
        response = client.conversations_create(
            name=nombre,
            is_private=True
        )
        log(f"✅ Canal creado: {response['channel']['id']}")
        return response['channel']['id']
    except SlackApiError as e:
        if e.response['error'] == 'name_taken':
            log("⚠️ El canal ya existía, recuperando ID...")
            resp = client.conversations_list(types="private_channel")
            for ch in resp['channels']:
                if ch['name'] == nombre:
                    return ch['id']
        else:
            log(f"❌ Error creando canal: {e.response['error']}")
    return None

def procesar_archivos():
    usuarios = []
    for archivo in os.listdir(CARPETA):
        if archivo.endswith((".csv", ".xls", ".xlsx")):
            path = os.path.join(CARPETA, archivo)
            log(f"📂 Leyendo {path} ...")
            df = leer_archivo(path)
            if 'correo' in df.columns:
                for _, row in df.iterrows():
                    usuarios.append(row['correo'])
            else:
                log(f"⚠️ El archivo {archivo} no tiene columna 'correo'")
    return list(set(usuarios))  # eliminar duplicados

def usuarios_en_canal(canal_id):
    """Obtiene los usuarios que ya están en el canal"""
    miembros = []
    try:
        resp = client.conversations_members(channel=canal_id)
        miembros = resp['members']
    except SlackApiError as e:
        log(f"❌ Error obteniendo miembros del canal: {e.response['error']}")
    return miembros

def invitar_usuarios(canal_id, correos):
    """Valida si un usuario ya está en el canal antes de invitar"""
    log_acciones = []
    miembros_actuales = usuarios_en_canal(canal_id)

    for correo in correos:
        try:
            resp = client.users_lookupByEmail(email=correo)
            user_id = resp['user']['id']

            if user_id in miembros_actuales:
                log_acciones.append(f"ℹ️ {correo} ya estaba en el canal")
            else:
                client.conversations_invite(channel=canal_id, users=user_id)
                log_acciones.append(f"✅ {correo} agregado al canal")

        except SlackApiError as e:
            log_acciones.append(f"❌ {correo} no se pudo agregar: {e.response['error']}")

    return log_acciones

# ==============================
# Logging con fecha
# ==============================
def log(mensaje):
    print(mensaje)
    fecha = datetime.now().strftime("%Y%m%d")
    with open(f"resultado_{fecha}.log", "a", encoding="utf-8") as f:
        f.write(mensaje + "\n")

# ==============================
# Flujo principal
# ==============================
if __name__ == "__main__":
    correos = procesar_archivos()
    canal_id = crear_o_recuperar_canal(NOMBRE_CANAL)
    if canal_id:
        resultado = invitar_usuarios(canal_id, correos)
        for r in resultado:
            log(r)
        log("📄 Proceso terminado.")
