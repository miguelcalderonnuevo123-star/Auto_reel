# -*- coding: utf-8 -*-
"""
BOT_NUBE.py — Motor completo TikTok -> AUTO_REEL -> Instagram Reels.
Incluye:
- [Mejora 1] Bandeja de Telegram (lee links enviados a tu bot de Telegram @Maykel0007_bot y te avisa al publicar).
- [Mejora 2] Cola de videos (cola_videos.txt) para ir soltando de a 1 video en tus Horas Pico.
- [Mejora 4] Portada (Miniatura) automática: toma un fotograma limpio del segundo 3.5, le estampa el título y lo sube como portada oficial del Reel.
- [Mejora 6] Tapado inteligente de marca de agua (AUTO / ARRIBA / ABAJO / NO) con tu placa dorada @frutnovelas776.
"""

import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Alinear reloj del sistema en Linux (GitHub Actions) con IP Verizon Washington DC (UTC-5)
os.environ.setdefault("TZ", "America/New_York")
if hasattr(time, "tzset"):
    try:
        time.tzset()
    except Exception:
        pass

import AUTO_REEL

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE, "assets")
HISTORIAL_PATH = os.path.join(BASE, "historial_bot.json")
COLA_PATH = os.path.join(BASE, "cola_videos.txt")
GRANJA_PATH = os.path.join(BASE, "cuentas_granja.json")
COOKIES_IG_LOCAL = os.path.join(BASE, "refs", "cookies_insta.txt")
COOKIES_IG_ALT = r"C:\Users\piade\Desktop\Descargar videos gratis\cookies_insta.txt"
TOKEN_TG_LOCAL = r"C:\Users\piade\Desktop\Descargar videos gratis\token_insta.txt"

TIKTOK_USER_URL = os.environ.get("TIKTOK_USER_URL", "https://www.tiktok.com/@helloword.visuals").strip()
TIKTOK_CHANNEL_ID = os.environ.get(
    "TIKTOK_CHANNEL_ID",
    "MS4wLjABAAAACLle2hko75dXsCGmRLFp0i-pA-FOH-Ds8uJ7Nr7ETr6Mt22MsXZYMKxKmRjH3R7K",
).strip()

DEFAULT_HASHTAGS = ["#frutinovelas", "#fruit", "#foodstory", "#partii", "#capibara"]
DEFAULT_HOOK_FALLBACK = "HISTORIA COMPLETA"
BADGE_TEXT = os.environ.get("BADGE_TEXT", "@frutnovelas776").strip()

IG_DEVICE = {
    "android_version": 30,
    "android_release": "11",
    "dpi": "420dpi",
    "resolution": "1080x2400",
    "manufacturer": "samsung",
    "device": "SM-A525F",
    "model": "Galaxy A52",
    "cpu": "universal",
}


# ============================================================
#   HISTORIAL Y COLA DE VIDEOS (MEJORA 2)
# ============================================================

def cargar_granja():
    """Carga la configuración de cuentas de cuentas_granja.json."""
    if os.path.exists(GRANJA_PATH):
        try:
            with open(GRANJA_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "cuentas" in data:
                    return data["cuentas"]
        except Exception as e:
            print(f"  Aviso leyendo cuentas_granja.json: {e}")
    return {
        "cuenta1": {
            "activa": True,
            "nombre": "Frutinovelas Principal",
            "secret_sessionid": "IG_SESSIONID",
            "tiktok_source_url": TIKTOK_USER_URL,
            "tiktok_channel_id": TIKTOK_CHANNEL_ID,
            "auto_monitor": False,
            "hashtags_default": DEFAULT_HASHTAGS,
            "cta": AUTO_REEL.CTA,
            "estilo_unico": {
                "zoom_w": 1090,
                "zoom_h": 1939,
                "cta_color": "yellow",
                "speed_factor": 1.0,
                "trim_start": 0.0,
            },
            "device": IG_DEVICE,
            "proxy": "",
        }
    }


def cargar_historial():
    if os.path.exists(HISTORIAL_PATH):
        try:
            with open(HISTORIAL_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"  Aviso: no se pudo leer historial_bot.json ({e}), iniciando estructura limpia.")
    return {
        "account_url": TIKTOK_USER_URL,
        "channel_id": TIKTOK_CHANNEL_ID,
        "processed_ids": [],
        "series_counts": {},
        "telegram_last_update_id": 0,
        "telegram_chat_id": None,
        "history": [],
    }


def guardar_historial(data):
    if isinstance(data, dict):
        if isinstance(data.get("processed_ids"), list):
            data["processed_ids"] = data["processed_ids"][:500]
        if isinstance(data.get("huellas_videos"), list):
            data["huellas_videos"] = data["huellas_videos"][:300]
        if isinstance(data.get("history"), list):
            data["history"] = data["history"][:150]
        if isinstance(data.get("series_counts"), dict) and len(data["series_counts"]) > 300:
            items_sc = list(data["series_counts"].items())[-300:]
            data["series_counts"] = dict(items_sc)
        if isinstance(data.get("auto_diario_estado"), dict):
            hoy_iso = datetime.now().date().isoformat()
            for _cid_est, _est in list(data["auto_diario_estado"].items()):
                if isinstance(_est, dict) and _est.get("fecha") and _est.get("fecha") < (datetime.now() - timedelta(days=7)).date().isoformat():
                    data["auto_diario_estado"].pop(_cid_est, None)
    with open(HISTORIAL_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def leer_cola_videos():
    """Lee cola_videos.txt. Cada línea puede ser 'URL' o 'URL | HOOK PERSONALIZADO'."""
    if not os.path.exists(COLA_PATH):
        return []
    items = []
    with open(COLA_PATH, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            partes = [p.strip() for p in line.split("|", 1)]
            url = partes[0]
            hook = partes[1] if len(partes) > 1 else ""
            if "tiktok.com" in url:
                items.append({"url": url, "hook": hook, "raw_line": line})
    return items


def quitar_de_cola(url_procesada):
    """Elimina de cola_videos.txt el link ya subido."""
    if not os.path.exists(COLA_PATH):
        return
    nuevas = []
    quitado = False
    with open(COLA_PATH, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not quitado and line and not line.startswith("#") and url_procesada in line:
                quitado = True
                continue
            nuevas.append(raw.rstrip("\r\n"))
    with open(COLA_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(nuevas) + ("\n" if nuevas else ""))


def agregar_a_cola(url, hook=""):
    linea = f"{url} | {hook}".strip(" |")
    with open(COLA_PATH, "a", encoding="utf-8") as f:
        f.write(linea + "\n")


# ============================================================
#   INTEGRACIÓN CON TELEGRAM (MEJORA 1)
# ============================================================

def obtener_token_telegram():
    tok = os.environ.get("TELEGRAM_TOKEN", "").strip()
    if not tok and os.path.exists(TOKEN_TG_LOCAL):
        try:
            tok = open(TOKEN_TG_LOCAL, encoding="utf-8").read().strip()
        except Exception:
            pass
    return tok


def enviar_mensaje_telegram(chat_id, texto, botones=None):
    tok = obtener_token_telegram()
    if not tok or not chat_id:
        return None
    payload = {"chat_id": chat_id, "text": texto, "parse_mode": "HTML", "disable_web_page_preview": False}
    if botones:
        payload["reply_markup"] = {"inline_keyboard": botones}
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json=payload,
            timeout=15,
        )
        if r.status_code != 200:
            payload.pop("parse_mode", None)
            r = requests.post(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                json=payload,
                timeout=15,
            )
        if r.status_code == 200:
            return ((r.json() or {}).get("result") or {}).get("message_id")
    except Exception as e:
        print(f"  Aviso Telegram: {e}")
    return None


def borrar_mensaje_telegram(chat_id, message_id):
    tok = obtener_token_telegram()
    if not tok or not chat_id or not message_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{tok}/deleteMessage",
            json={"chat_id": chat_id, "message_id": message_id},
            timeout=10,
        )
    except Exception:
        pass


def enviar_foto_telegram(chat_id, photo_path, caption=""):
    """Envía una imagen (ej. portada del Reel) a Telegram."""
    tok = obtener_token_telegram()
    if not tok or not chat_id or not photo_path or not os.path.exists(photo_path):
        return False
    url = f"https://api.telegram.org/bot{tok}/sendPhoto"
    data = {"chat_id": chat_id, "caption": caption[:1024], "parse_mode": "HTML"}
    try:
        with open(photo_path, "rb") as f:
            r = requests.post(url, data=data, files={"photo": f}, timeout=60)
        return r.status_code == 200
    except Exception:
        return False


def enviar_video_telegram(chat_id, video_path, caption="", botones=None, meta=None):
    """
    Envía un video renderizado en HD a Telegram con soporte de streaming y botones de acción.
    Si el video excede el límite estricto de Telegram (50 MB), lo comprime de forma ultrarrápida.
    Además, notifica al Cloudflare Worker con el file_path para que la colaboradora pueda descargarlo desde la Web.
    """
    tok = obtener_token_telegram()
    if not tok or not chat_id or not os.path.exists(video_path):
        return False

    tam_mb = os.path.getsize(video_path) / (1024 * 1024)
    video_final = video_path
    video_comprimido_temp = None

    if tam_mb > 49.0:
        print(f"  ⚠️ Video de {tam_mb:.1f} MB supera el límite de Telegram (49 MB). Optimizando con calidad alta...")
        video_comprimido_temp = video_path + ".tg_opt.mp4"
        dur_v = AUTO_REEL.get_duration(video_path) or 60.0
        # Bitrate seguro para quedar en ~45 MB sin pixelar
        target_bitrate = max(1800, min(3200, int((44 * 8 * 1024) / max(dur_v, 10)) - 96))
        cmd_c = [
            AUTO_REEL.FFMPEG, "-y", "-i", video_path,
            "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high",
            "-crf", "22", "-maxrate", f"{target_bitrate}k", "-bufsize", f"{target_bitrate * 2}k",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", video_comprimido_temp
        ]
        AUTO_REEL.run(cmd_c, timeout=120)
        if os.path.exists(video_comprimido_temp) and os.path.getsize(video_comprimido_temp) > 0:
            video_final = video_comprimido_temp
            print(f"  ✅ Optimizado para Telegram (Calidad Alta): {os.path.getsize(video_final)/(1024*1024):.1f} MB (maxrate: {target_bitrate}k)")

    url = f"https://api.telegram.org/bot{tok}/sendVideo"
    data = {
        "chat_id": chat_id,
        "caption": caption[:1024],  # Límite de caption en Telegram
        "parse_mode": "HTML",
        "supports_streaming": "true"
    }
    if botones:
        data["reply_markup"] = json.dumps({"inline_keyboard": botones})
    try:
        with open(video_final, "rb") as f:
            r = requests.post(url, data=data, files={"video": f}, timeout=180)
        if r.status_code == 200:
            print("  ✅ Video entregado con éxito a Telegram.")
            res_json = r.json()
            vid_meta = (res_json.get("result") or {}).get("video") or (res_json.get("result") or {}).get("document") or {}
            f_id = vid_meta.get("file_id")
            f_path = ""
            if f_id:
                try:
                    r_fp = requests.get(f"https://api.telegram.org/bot{tok}/getFile?file_id={f_id}", timeout=15)
                    if r_fp.status_code == 200:
                        f_path = (r_fp.json().get("result") or {}).get("file_path", "")
                        if f_path:
                            worker_url = "https://wild-snowflake-a34c.maykellazaro60.workers.dev/api/video-ready"
                            _int_tok = os.environ.get("INTERNAL_API_TOKEN", "").strip()
                            _w_hdrs = {"X-Internal-Token": _int_tok} if _int_tok else {}
                            requests.post(worker_url, headers=_w_hdrs, json={
                                "file_id": f_id,
                                "file_path": f_path,
                                "hook": (meta or {}).get("hook", ""),
                                "caption": (meta or {}).get("caption", caption),
                                "video_url": (meta or {}).get("video_url", ""),
                                "account": (meta or {}).get("account", "novelas_frutosass")
                            }, timeout=15)
                            print(f"  🌐 Notificado a la Web para descarga directa del colaborador (file_path: {f_path}).")
                except Exception as e_w:
                    print(f"  Aviso enviando señal a Cloudflare Worker: {e_w}")

            if video_comprimido_temp and os.path.exists(video_comprimido_temp):
                try:
                    os.remove(video_comprimido_temp)
                except Exception:
                    pass
            return f_path if f_path else True
        else:
            print(f"  Aviso Telegram sendVideo (HTTP {r.status_code}): {r.text}")
            # Respaldo garantizado por texto si el video no cupo en Telegram
            if caption and chat_id:
                print("  Enviando mensaje de respaldo por texto a Telegram...")
                enviar_mensaje_telegram(chat_id, caption, botones=botones)
            return False
    except Exception as e:
        print(f"  Error enviando video a Telegram: {e}")
        if caption and chat_id:
            enviar_mensaje_telegram(chat_id, caption, botones=botones)
        return False


def revisar_bandeja_telegram(historial):
    """
    Lee mensajes y toques de botones en tu bot de Telegram (@Maykel0007_bot) desde la nube:
    - Cuando pegas solo el link de TikTok -> te muestra 2 botones claros:
        [ 🍓 Subir a @frutnovelas776 ]
        [ 🍍 Subir a @novelas_frutosass ]
    - Cuando tocas uno de los dos botones -> sube ese video inmediatamente a la cuenta elegida.
    """
    tok = obtener_token_telegram()
    if not tok:
        return None, "", "frutnovelas776"

    offset = int(historial.get("telegram_last_update_id") or 0) + 1
    try:
        r = requests.get(
            f"https://api.telegram.org/bot{tok}/getUpdates",
            params={"offset": offset, "timeout": 5},
            timeout=15,
        )
        data = r.json()
        if not data.get("ok"):
            return None, "", "frutnovelas776"
    except Exception as e:
        print(f"  Aviso consultando Telegram: {e}")
        return None, "", "frutnovelas776"

    acciones_listas = []
    links_esperando_boton = []
    respondio_start = False

    for upd in data.get("result", []):
        upd_id = upd.get("update_id", 0)
        if upd_id >= offset:
            historial["telegram_last_update_id"] = upd_id

        # 1) Si el usuario tocó uno de los botones de cuenta
        if "callback_query" in upd:
            cq = upd["callback_query"]
            cq_id = cq.get("id")
            msg_cq = cq.get("message") or {}
            chat_id = (msg_cq.get("chat") or {}).get("id")
            if chat_id:
                historial["telegram_chat_id"] = chat_id
            try:
                requests.post(f"https://api.telegram.org/bot{tok}/answerCallbackQuery", json={"callback_query_id": cq_id}, timeout=10)
            except Exception:
                pass

            cb_data = cq.get("data") or ""
            if cb_data.startswith("subir:"):
                cuenta_elegida = cb_data.split(":", 1)[1].strip()
                pend = historial.get("telegram_pending_video") or {}
                url_pend = pend.get("url") or ""
                hook_pend = pend.get("hook") or ""
                if url_pend:
                    acciones_listas.append((url_pend, hook_pend, cuenta_elegida, chat_id))
                    historial["telegram_pending_video"] = None
            continue

        # 2) Si el usuario envió un mensaje de texto
        msg = upd.get("message") or upd.get("edited_message") or {}
        txt = (msg.get("text") or "").strip()
        chat_id = (msg.get("chat") or {}).get("id")
        if chat_id:
            historial["telegram_chat_id"] = chat_id

        if txt.startswith("/start") and chat_id and not respondio_start:
            enviar_mensaje_telegram(
                chat_id,
                "☁️ ¡Bot en la Nube conectado a tus cuentas!\n\n"
                "Solo pégame cualquier link de TikTok aquí y te saldrán los botones:\n"
                "🍓 @frutnovelas776\n"
                "🍍 @novelas_frutuossass\n"
                "🍇 @novel_asanimadas\n\n"
                "¡Tocas el botón de la cuenta donde lo quieras subir y listo!"
            )
            respondio_start = True
            guardar_historial(historial)

        if "tiktok.com" in txt:
            partes = [p.strip() for p in txt.split("|", 1)]
            m_url = re.search(r"(https?://[^\s]+tiktok\.com[^\s]+)", partes[0])
            if m_url:
                url_tk = m_url.group(1)
                hook_tk = partes[1] if len(partes) > 1 else ""
                links_esperando_boton.append((url_tk, hook_tk, chat_id))

    if acciones_listas:
        guardar_historial(historial)
        primero_url, primero_hook, primero_cuenta, chat_id = acciones_listas[0]
        for extra_url, extra_hook, extra_cuenta, _ in acciones_listas[1:]:
            agregar_a_cola(f"{extra_cuenta} {extra_url}", extra_hook)
        enviar_mensaje_telegram(
            chat_id,
            f"🚀 Subiendo tu video a @{primero_cuenta}...\n{primero_url}\n\nTe aviso en 1-2 minutos con el link del Reel."
        )
        return primero_url, primero_hook, primero_cuenta

    if links_esperando_boton:
        ult_url, ult_hook, chat_id = links_esperando_boton[-1]
        historial["telegram_pending_video"] = {"url": ult_url, "hook": ult_hook}
        guardar_historial(historial)
        botones = [
            [{"text": "🍓 Subir a @frutnovelas776", "callback_data": "subir:frutnovelas776"}],
            [{"text": "🍍 Subir a @novelas_frutosass", "callback_data": "subir:novelas_frutosass"}],
            [{"text": "🍍 Subir a @novelas_frutuossass", "callback_data": "subir:novelas_frutuossass"}],
            [{"text": "🍇 Subir a @novel_asanimadas", "callback_data": "subir:novel_asanimadas"}],
        ]
        hook_info = f"\n📌 Hook: {ult_hook}" if ult_hook else "\n📌 Hook: Automático de la descripción"
        enviar_mensaje_telegram(
            chat_id,
            f"🎬 Video recibido:\n{ult_url}{hook_info}\n\n👇 ¿A cuál de tus cuentas lo quieres subir?",
            botones=botones,
        )
        return None, "", "frutnovelas776"

    return None, "", "frutnovelas776"


# ============================================================
#   TAPADO INTELIGENTE DE MARCA DE AGUA (MEJORA 6)
# ============================================================

def crear_placa_dorada(texto=None):
    """Crea una placa estética y personalizada con el nombre de la cuenta para tapar marcas ajenas."""
    texto = (texto or BADGE_TEXT).strip()
    if not texto.startswith("@"):
        texto = f"@{texto}"
    w, h = 360, 56
    badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge)
    draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=10, fill=(18, 16, 14, 255), outline=(255, 200, 40, 255), width=2)

    font_path = r"C:\Windows\Fonts\arialbd.ttf" if os.name == "nt" else os.path.join(ASSETS_DIR, "arialbd.ttf")
    try:
        font = ImageFont.truetype(font_path, 28)
    except Exception:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), texto, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (w - tw) // 2
    ty = (h - th) // 2 - 2
    draw.text((tx, ty), texto, font=font, fill=(255, 230, 100, 255))

    temp_badge = os.path.join(tempfile.gettempdir(), f"badge_{re.sub(r'[^a-zA-Z0-9]', '', texto)}.png")
    badge.save(temp_badge)
    return temp_badge


def detectar_posicion_marca(video_path, modo_marca="auto", badge_text=None):
    """
    Devuelve (x, y, descripcion) sobre lienzo 1080x1920 o None si modo_marca == 'no'.
    Modos: 'auto', 'arriba', 'abajo', 'no'
    """
    modo = (modo_marca or "auto").strip().lower()
    if modo in ("no", "none", "false", "0", "off"):
        return None

    if modo == "arriba":
        return 650, 320, "ARRIBA (Forzado)"
    if modo == "abajo":
        return 360, 1460, "ABAJO (Forzado)"

    # Si la cuenta no es del nicho Frutinovelas (ej: aventuras56_6), saltar el escaneo OpenCV de plantillas de frutas
    b_low = (badge_text or "").lower()
    if b_low and not any(k in b_low for k in ("frut", "novela", "historia", "reino")):
        return None

    # Modo 'auto': usa OpenCV y las plantillas en assets/ si están disponibles
    try:
        import cv2
        t_fruti_path = os.path.join(ASSETS_DIR, "frutirealidades.png")
        t_cartoon_path = os.path.join(ASSETS_DIR, "fruticartoon.png")
        if os.path.exists(t_fruti_path) and os.path.exists(t_cartoon_path):
            temp_jpg = os.path.join(tempfile.gettempdir(), "frame_detect_wm.jpg")
            subprocess.run(
                [AUTO_REEL.FFMPEG, "-y", "-ss", "6", "-i", video_path, "-vf", "scale=1080:1920", "-vframes", "1", "-q:v", "2", temp_jpg],
                capture_output=True,
            )
            if os.path.exists(temp_jpg):
                frame = cv2.imread(temp_jpg, cv2.IMREAD_GRAYSCALE)
                t_fruti = cv2.imread(t_fruti_path, cv2.IMREAD_GRAYSCALE)
                t_cartoon = cv2.imread(t_cartoon_path, cv2.IMREAD_GRAYSCALE)
                try:
                    os.remove(temp_jpg)
                except Exception:
                    pass
                if frame is not None and t_fruti is not None and t_cartoon is not None:
                    h, w = frame.shape
                    res_t = cv2.matchTemplate(frame[0:int(h * 0.4), int(w * 0.3):w], t_fruti, cv2.TM_CCOEFF_NORMED)
                    st = cv2.minMaxLoc(res_t)[1]
                    res_b = cv2.matchTemplate(frame[int(h * 0.6):h, int(w * 0.1):int(w * 0.9)], t_cartoon, cv2.TM_CCOEFF_NORMED)
                    sb = cv2.minMaxLoc(res_b)[1]
                    if st > 0.45 and st > sb:
                        return 650, 320, f"ARRIBA (Detectada {int(st*100)}%)"
                    elif sb > 0.40:
                        return 360, 1460, f"ABAJO (Detectada {int(sb*100)}%)"
    except Exception:
        pass

    return None


def aplicar_placa_marca(video_path, modo_marca="auto", badge_text=None):
    """Si detecta marca de agua (o si el modo es forzado), estampa la placa personalizada con la cuenta actual."""
    pos = detectar_posicion_marca(video_path, modo_marca, badge_text=badge_text)
    if not pos:
        print("  Marca de agua: No se detectó marca externa. Video limpio.")
        return False

    nombre_badge = (badge_text or BADGE_TEXT).strip()
    x, y, desc_pos = pos
    print(f"  Tapando marca de agua en posición {desc_pos} (X={x}, Y={y}) con placa propia {nombre_badge}...")
    badge_png = crear_placa_dorada(nombre_badge)
    tmp_out = video_path + ".wm.mp4"

    cmd = [
        AUTO_REEL.FFMPEG, "-y",
        "-i", video_path,
        "-i", badge_png,
        "-filter_complex", f"[0:v][1:v]overlay={x}:{y}[v]",
        "-map", "[v]", "-map", "0:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
        "-c:a", "copy",
        "-movflags", "+faststart",
        tmp_out,
    ]
    rc, _ = AUTO_REEL.run_ff(cmd)
    if rc == 0 and os.path.exists(tmp_out) and os.path.getsize(tmp_out) > 10000:
        os.replace(tmp_out, video_path)
        print(f"  Placa dorada {nombre_badge} aplicada con éxito.")
        try:
            os.remove(badge_png)
        except Exception:
            pass
        return True
    return False


# ============================================================
#   PORTADAS DRAMÁTICAS CON "FRAME HUNTER"
# ============================================================

def cazar_mejor_fotograma(video_path, dur, min_t=1.0):
    """
    FRAME HUNTER V3.1 PARALELO: Escanea 6 fotogramas candidatos en paralelo,
    preserva proporción (sin deformar horizontales) y pondera nitidez + color
    en el centro 1:1 (donde van los rostros/acción), descartando frames oscuros o planos.
    """
    import concurrent.futures
    from PIL import ImageFilter, ImageStat

    dur_f = max(2.0, float(dur or 15.0))
    t_min = max(min_t, min(2.0, dur_f * 0.10))
    t_max = min(max(4.5, dur_f * 0.72), max(t_min + 1.0, dur_f - 2.5))
    paso = (t_max - t_min) / 5.0 if t_max > t_min else 0.4
    candidatos = [round(t_min + i * paso, 2) for i in range(6)]

    def _score_region(im_reg):
        stat = ImageStat.Stat(im_reg)
        brillo = sum(stat.mean[:3]) / 3.0
        color_score = sum(stat.stddev[:3]) / 3.0
        if brillo < 32 or brillo > 232 or color_score < 12:
            factor_brillo = 0.12
        else:
            factor_brillo = 1.0 - (abs(brillo - 128) / 128.0) * 0.30
        edges = im_reg.filter(ImageFilter.FIND_EDGES)
        edge_score = sum(ImageStat.Stat(edges).mean[:3]) / 3.0
        return (color_score * 1.4 + edge_score * 2.6) * factor_brillo

    def _evaluar_frame(t):
        tmp_frame = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        tmp_frame.close()
        puntaje = -1.0
        try:
            cmd = [
                AUTO_REEL.FFMPEG, "-y",
                "-ss", str(t),
                "-i", video_path,
                "-vf", "scale=360:640:force_original_aspect_ratio=increase,crop=360:640",
                "-vframes", "1",
                "-q:v", "4",
                tmp_frame.name
            ]
            AUTO_REEL.run(cmd, timeout=10)
            if os.path.exists(tmp_frame.name) and os.path.getsize(tmp_frame.name) > 1000:
                with Image.open(tmp_frame.name) as im:
                    im_rgb = im.convert("RGB")
                    # Ponderar 65% centro 1:1 (rostros/sujeto) + 35% escena completa
                    centro = im_rgb.crop((0, 140, 360, 500))
                    puntaje = _score_region(centro) * 0.65 + _score_region(im_rgb) * 0.35
        except Exception:
            pass
        finally:
            if os.path.exists(tmp_frame.name):
                try:
                    os.remove(tmp_frame.name)
                except Exception:
                    pass
        return (puntaje, t)

    mejor_t = min(3.5, max(1.0, dur_f * 0.3))
    mejor_puntaje = -1.0
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for puntaje, t in pool.map(_evaluar_frame, candidatos):
            if puntaje > mejor_puntaje:
                mejor_puntaje = puntaje
                mejor_t = t

    print(f"  🎯 Frame Hunter V3.1 (6 frames) seleccionó t={mejor_t:.2f}s (puntaje: {mejor_puntaje:.1f})")
    return mejor_t


# ============================================================
#   ESTILOS VIRALES DINÁMICOS (ROTACIÓN POR PUBLICACIÓN)
# ============================================================
ESTILOS_VIRALES = [
    {
        "name": "Cine Dorado Pro",
        "layout": 0,
        "font": "Poppins-ExtraBold.ttf",
        "accent_hex": "#FFE066",
        "fill": (15, 15, 20, 215),
        "outline": (255, 200, 55, 255),
        "accent": (255, 224, 95, 255),
        "grad_top": (255, 244, 175),
        "grad_bot": (235, 152, 20),
        "glow": (255, 180, 35, 120),
    },
    {
        "name": "Glassmorphism Cyan Pro",
        "layout": 1,
        "font": "Poppins-ExtraBold.ttf",
        "accent_hex": "#00D7FF",
        "fill": (14, 18, 30, 145),
        "outline": (0, 215, 255, 240),
        "accent": (130, 245, 255, 255),
        "grad_top": (130, 245, 255),
        "grad_bot": (0, 185, 255),
        "glow": (0, 210, 255, 95),
    },
    {
        "name": "Poster Cine Fuego Pro",
        "layout": 2,
        "font": "BebasNeue-Regular.ttf",
        "accent_hex": "#FF3B5C",
        "fill": (18, 10, 16, 220),
        "outline": (255, 59, 92, 245),
        "accent": (255, 125, 85, 255),
        "grad_top": (255, 130, 85),
        "grad_bot": (235, 25, 65),
        "glow": (255, 55, 75, 130),
    },
    {
        "name": "Glassmorphism Coral Pro",
        "layout": 3,
        "font": "Poppins-ExtraBold.ttf",
        "accent_hex": "#FF6B81",
        "fill": (22, 12, 22, 145),
        "outline": (255, 90, 115, 240),
        "accent": (255, 185, 195, 255),
        "grad_top": (255, 195, 160),
        "grad_bot": (255, 65, 108),
        "glow": (255, 75, 110, 105),
    },
    {
        "name": "Cine Esmeralda Pro",
        "layout": 4,
        "font": "BebasNeue-Regular.ttf",
        "accent_hex": "#39FF14",
        "fill": (10, 22, 16, 220),
        "outline": (57, 255, 120, 240),
        "accent": (160, 255, 140, 255),
        "grad_top": (195, 255, 145),
        "grad_bot": (20, 215, 115),
        "glow": (35, 235, 120, 115),
    },
    {
        "name": "Violeta Luxury Pro",
        "layout": 5,
        "font": "Poppins-ExtraBold.ttf",
        "accent_hex": "#C864FF",
        "fill": (18, 8, 28, 220),
        "outline": (215, 105, 255, 255),
        "accent": (240, 175, 255, 255),
        "grad_top": (240, 175, 255),
        "grad_bot": (168, 55, 255),
        "glow": (190, 75, 255, 135),
    },
    {
        "name": "Editorial Blanco Pro",
        "layout": 6,
        "font": "Poppins-ExtraBold.ttf",
        "accent_hex": "#F8DC91",
        "fill": (14, 14, 18, 220),
        "outline": (248, 220, 145, 250),
        "accent": (255, 235, 175, 255),
        "grad_top": (255, 255, 255),
        "grad_bot": (215, 220, 232),
        "glow": (255, 235, 175, 70),
    },
    {
        "name": "Glassmorphism Ambar Pro",
        "layout": 7,
        "font": "Poppins-ExtraBold.ttf",
        "accent_hex": "#FFC637",
        "fill": (26, 18, 10, 150),
        "outline": (255, 198, 55, 240),
        "accent": (255, 242, 165, 255),
        "grad_top": (255, 242, 165),
        "grad_bot": (242, 160, 25),
        "glow": (255, 188, 45, 115),
    },
    {
        "name": "Thriller Azul Pro",
        "layout": 8,
        "font": "BebasNeue-Regular.ttf",
        "accent_hex": "#239BFF",
        "fill": (6, 12, 26, 230),
        "outline": (35, 155, 255, 245),
        "accent": (150, 235, 255, 255),
        "grad_top": (150, 235, 255),
        "grad_bot": (25, 125, 255),
        "glow": (35, 155, 255, 145),
    },
    {
        "name": "Serie Carmesi Pro",
        "layout": 9,
        "font": "Poppins-ExtraBold.ttf",
        "accent_hex": "#EB1430",
        "fill": (16, 8, 12, 235),
        "outline": (235, 20, 48, 255),
        "accent": (255, 115, 125, 255),
        "grad_top": (255, 115, 125),
        "grad_bot": (232, 18, 52),
        "glow": (245, 30, 65, 135),
    },
]


def obtener_siguiente_estilo(cuenta_id, historial=None):
    """
    Calcula el siguiente estilo viral (fuente + paleta) para una cuenta específica,
    garantizando que publicaciones consecutivas de la misma cuenta NUNCA se repitan.
    """
    historial = historial if isinstance(historial, dict) else {}
    posts_cuenta = sum(
        1 for h in (historial.get("history") or [])
        if cuenta_id in (h.get("accounts") or [])
    )
    rot_offset = int((historial.get("account_style_rot") or {}).get(cuenta_id, 0))
    idx = (posts_cuenta + rot_offset) % len(ESTILOS_VIRALES)

    # Avanzar el offset para la siguiente publicación de esta cuenta
    if "account_style_rot" not in historial or not isinstance(historial["account_style_rot"], dict):
        historial["account_style_rot"] = {}
    historial["account_style_rot"][cuenta_id] = rot_offset + 1

    return ESTILOS_VIRALES[idx]


def generar_portada_reel(video_path, hook_txt, dur, estilo_idx=0, raw_video_path=None, cfg_cuenta=None, cuenta_id=None, estilo_rotativo=None):
    """
    Usa Frame Hunter sobre el video limpio (sin textos duplicados) y estampa
    un título de alto impacto en el tercio superior de la zona 1:1 de Instagram.
    Deja el centro completamente libre para no tapar los rostros de los personajes.
    Aplica tipografía y paleta viral rotativa coordinada con el video.
    Devuelve la ruta del archivo .jpg.
    """
    video_origen = raw_video_path if (raw_video_path and os.path.exists(raw_video_path)) else video_path
    min_seg = 1.0 if (video_origen == raw_video_path) else 2.6
    t_captura = cazar_mejor_fotograma(video_origen, dur, min_t=min_seg)
    cover_jpg = video_path + ".cover.jpg"

    cmd = [
        AUTO_REEL.FFMPEG, "-y",
        "-ss", f"{t_captura:.2f}",
        "-i", video_origen,
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-vframes", "1",
        "-q:v", "2",
        cover_jpg,
    ]
    AUTO_REEL.run(cmd, timeout=30)
    if not os.path.exists(cover_jpg):
        return None

    try:
        import math
        from PIL import ImageEnhance, ImageFilter
        img_rgb = Image.open(cover_jpg).convert("RGB")
        # Color grading cinematográfico: micro-contraste (+12%), color (+10%), nitidez (+18%) + viñeta radial suave
        img_rgb = ImageEnhance.Contrast(img_rgb).enhance(1.12)
        img_rgb = ImageEnhance.Color(img_rgb).enhance(1.10)
        img_rgb = ImageEnhance.Sharpness(img_rgb).enhance(1.18)
        w, h = img_rgb.size
        vig = Image.new("L", (w // 4, h // 4), 255)
        vd = ImageDraw.Draw(vig)
        cx, cy = w // 8, h // 8
        max_r = math.hypot(cx, cy)
        for r_step in range(int(max_r), 0, -4):
            frac = r_step / max_r
            val = int(255 - 105 * max(0.0, (frac - 0.56) / 0.44) ** 1.7)
            vd.ellipse([cx - r_step, cy - r_step, cx + r_step, cy + r_step], fill=max(120, val))
        vig = vig.resize((w, h), Image.Resampling.BILINEAR)
        img = Image.composite(img_rgb, Image.new("RGB", (w, h), (6, 8, 14)), vig).convert("RGBA")

        # 1. Resolver estilo y layout rotativo V3.2 Studio (10 diseños pro que rotan en TODAS las cuentas)
        n_estilos = len(ESTILOS_VIRALES)
        base_sel = ESTILOS_VIRALES[estilo_idx % n_estilos]
        if estilo_rotativo and isinstance(estilo_rotativo, dict):
            layout_id = int(estilo_rotativo.get("layout", estilo_idx % n_estilos)) % n_estilos
            ref_sel = ESTILOS_VIRALES[layout_id]
            cfg_estilo = {
                "fill": tuple(estilo_rotativo.get("fill", ref_sel["fill"])),
                "outline": tuple(estilo_rotativo.get("outline", ref_sel["outline"])),
                "accent": tuple(estilo_rotativo.get("accent", ref_sel["accent"])),
                "grad_top": tuple(estilo_rotativo.get("grad_top", ref_sel["grad_top"])),
                "grad_bot": tuple(estilo_rotativo.get("grad_bot", ref_sel["grad_bot"])),
                "glow": tuple(estilo_rotativo.get("glow", ref_sel["glow"])),
                "name": estilo_rotativo.get("name", ref_sel["name"]),
                "layout": layout_id,
            }
            font_file = estilo_rotativo.get("font") or ref_sel["font"]
        else:
            cfg_estilo = base_sel
            layout_id = int(base_sel.get("layout", estilo_idx % n_estilos)) % n_estilos
            font_file = base_sel.get("font") or "Poppins-ExtraBold.ttf"

        def _resolver_fuente(fname, size):
            candidatos_f = [os.path.join(ASSETS_DIR, fname)]
            if os.name == "nt":
                candidatos_f.append(os.path.join(r"C:\Windows\Fonts", fname))
            candidatos_f.extend([
                os.path.join(ASSETS_DIR, "Poppins-ExtraBold.ttf"),
                os.path.join(ASSETS_DIR, "arialbd.ttf"),
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            ])
            for fp in candidatos_f:
                if os.path.exists(fp):
                    try:
                        return ImageFont.truetype(fp, size)
                    except Exception:
                        continue
            return ImageFont.load_default()

        def _ajustar_linea(fname, texto_ln, max_w=920, start_fs=92, min_fs=42):
            dummy = ImageDraw.Draw(Image.new("L", (10, 10)))
            fs_cur = start_fs
            f_cur = _resolver_fuente(fname, fs_cur)
            tw_cur = 0
            while fs_cur >= min_fs:
                f_cur = _resolver_fuente(fname, fs_cur)
                bb = dummy.textbbox((0, 0), texto_ln, font=f_cur)
                tw_cur = bb[2] - bb[0]
                if tw_cur <= max_w:
                    break
                fs_cur -= 2
            return f_cur, fs_cur, tw_cur

        def _gradiente_vertical(y_ini, y_fin, max_alpha, invertido=False):
            grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            gd = ImageDraw.Draw(grad)
            span = max(1, y_fin - y_ini)
            for y in range(y_ini, y_fin):
                t = (y - y_ini) / span
                a = int(max_alpha * ((t ** 1.45) if invertido else ((1.0 - t) ** 1.65)))
                gd.line([(0, y), (w, y)], fill=(6, 8, 16, a))
            return grad

        def _dibujar_texto_gradiente(canv, pos, texto_ln, f_obj, top_rgb, bot_rgb, glow_rgba=None, glow_r=18, shadow_a=210):
            tx, ty = pos
            tmask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(tmask).text((tx, ty), texto_ln, font=f_obj, fill=255)
            bb = tmask.getbbox()
            if not bb:
                return canv
            # 1) Sombra difusa GaussianBlur
            sh_m = Image.new("L", (w, h), 0)
            ImageDraw.Draw(sh_m).text((tx, ty + 10), texto_ln, font=f_obj, fill=shadow_a)
            sh_m = sh_m.filter(ImageFilter.GaussianBlur(radius=14))
            sh_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            sh_l.paste((0, 0, 0, 255), (0, 0), sh_m)
            canv = Image.alpha_composite(canv, sh_l)
            # 2) Glow ambiental difuso real
            if glow_rgba:
                gl_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                gl_l.paste(glow_rgba, (0, 0), tmask.filter(ImageFilter.GaussianBlur(radius=glow_r)))
                canv = Image.alpha_composite(canv, gl_l)
            # 3) Degradado vertical real dentro de los glifos
            x0, y0_b, x1, y1_b = bb
            gpatch = Image.new("RGBA", (x1 - x0, y1_b - y0_b), (0, 0, 0, 255))
            gpd = ImageDraw.Draw(gpatch)
            gh = max(1, y1_b - y0_b)
            for gy in range(gh):
                t = gy / gh
                r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
                g_c = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
                b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
                gpd.line([(0, gy), (x1 - x0, gy)], fill=(r, g_c, b, 255))
            tl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            tl.paste(gpatch, (x0, y0_b), tmask.crop(bb))
            return Image.alpha_composite(canv, tl)

        def _dibujar_glass_panel(canv, bx1, by1, bx2, by2, badge_txt, accent_pill, lns, top_rgb, bot_rgb, glow_rgba):
            # Desenfoque REAL del fotograma subyacente (Frosted Glassmorphism)
            patch = canv.crop((bx1, by1, bx2, by2)).filter(ImageFilter.GaussianBlur(radius=24))
            frosted = Image.alpha_composite(patch, Image.new("RGBA", patch.size, (14, 18, 30, 140)))
            rmask = Image.new("L", patch.size, 0)
            ImageDraw.Draw(rmask).rounded_rectangle([0, 0, patch.size[0] - 1, patch.size[1] - 1], radius=34, fill=255)
            # Sombra ambiental suave
            sh_g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(sh_g).rounded_rectangle([bx1, by1 + 14, bx2, by2 + 18], radius=34, fill=(0, 0, 0, 145))
            canv = Image.alpha_composite(canv, sh_g.filter(ImageFilter.GaussianBlur(radius=20)))
            canv.paste(frosted, (bx1, by1), rmask)
            # Borde fino + luz especular superior + badge brillante
            ov_g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            dg = ImageDraw.Draw(ov_g)
            dg.rounded_rectangle([bx1, by1, bx2, by2], radius=34, outline=(255, 255, 255, 95), width=2)
            dg.line([(bx1 + 42, by1 + 2), (bx2 - 42, by1 + 2)], fill=(255, 255, 255, 210), width=3)
            f_tag = _resolver_fuente("Poppins-SemiBold.ttf", 24)
            ptw_g = dg.textbbox((0, 0), badge_txt, font=f_tag)[2]
            dg.rounded_rectangle([bx1 + 40, by1 + 24, bx1 + 40 + ptw_g + 44, by1 + 64], radius=20, fill=accent_pill)
            dg.text((bx1 + 62, by1 + 29), badge_txt, font=f_tag, fill=(10, 16, 26, 255))
            canv = Image.alpha_composite(canv, ov_g)
            cur_y = by1 + 80
            for idx_l, ln_t in enumerate(lns[:3]):
                f_ln, fs_ln, _ = _ajustar_linea("Poppins-ExtraBold.ttf", ln_t, max_w=(bx2 - bx1 - 80), start_fs=68, min_fs=42)
                if idx_l == 0 and len(lns) > 1:
                    canv = _dibujar_texto_gradiente(canv, (bx1 + 40, cur_y), ln_t, f_ln, (255, 255, 255), (226, 236, 248), shadow_a=125)
                else:
                    canv = _dibujar_texto_gradiente(canv, (bx1 + 40, cur_y), ln_t, f_ln, top_rgb, bot_rgb, glow_rgba=glow_rgba, glow_r=16, shadow_a=125)
                cur_y += int(fs_ln * 1.15)
            return canv

        lineas = [l.strip() for l in (hook_txt or "").split("|") if l.strip()]
        if not lineas:
            lineas = ["NUEVA HISTORIA"]

        hook_up = " ".join(lineas).upper()
        if "PARTE" in hook_up or "CAPÍTULO" in hook_up or "CAPITULO" in hook_up:
            badge_din, kicker_din = "NUEVO EPISODIO", "N U E V O   E P I S O D I O"
        elif any(k in hook_up for k in ("SECRET", "NADIE", "INCREÍBLE", "INCREIBLE", "DESCUBRI", "VERDAD")):
            badge_din, kicker_din = "NO LO CREERÁS", "N O   L O   C R E E R Á S"
        elif any(k in hook_up for k in ("FINAL", "PAGÓ", "PAGO", "VENGANZA", "TRAICI")):
            badge_din, kicker_din = "GIRO INESPERADO", "G I R O   I N E S P E R A D O"
        else:
            badge_din, kicker_din = "HISTORIA VIRAL", "H I S T O R I A   V I R A L"

        if layout_id == 0:
            # PRO 1 — Cine / Netflix Dorado (Poppins ExtraBold + Degradado Metálico + Glow)
            img = Image.alpha_composite(img, _gradiente_vertical(0, 920, 225, invertido=False))
            ov0 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d0 = ImageDraw.Draw(ov0)
            fk = _resolver_fuente("Poppins-SemiBold.ttf", 28)
            ktw = d0.textbbox((0, 0), kicker_din, font=fk)[2]
            d0.line([(w // 2 - ktw // 2 - 86, 476), (w // 2 - ktw // 2 - 22, 476)], fill=(255, 212, 100, 220), width=3)
            d0.line([(w // 2 + ktw // 2 + 22, 476), (w // 2 + ktw // 2 + 86, 476)], fill=(255, 212, 100, 220), width=3)
            d0.text(((w - ktw) // 2, 460), kicker_din, font=fk, fill=(255, 222, 130, 245))
            img = Image.alpha_composite(img, ov0)
            y_cur = 504
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, twl = _ajustar_linea("Poppins-ExtraBold.ttf", ln, max_w=940, start_fs=(98 if is_hi else 86))
                if is_hi:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], glow_rgba=cfg_estilo["glow"], glow_r=22)
                else:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, (255, 255, 255), (215, 222, 235), glow_rgba=(255, 255, 255, 45), glow_r=12)
                y_cur += int(fsl * 1.12)

        elif layout_id == 1:
            # PRO 2 — Glassmorphism Real Cyan (tercio superior)
            alto_g = 110 + len(lineas[:3]) * 78
            img = _dibujar_glass_panel(img, 66, 468, w - 66, 468 + alto_g, badge_din, cfg_estilo["outline"], lineas, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], cfg_estilo["glow"])

        elif layout_id == 2:
            # PRO 3 — Póster Cine Fuego (Bebas Neue gigante en tercio inferior)
            img = Image.alpha_composite(img, _gradiente_vertical(980, h, 240, invertido=True))
            fsub, _, twsub = _ajustar_linea("Poppins-SemiBold.ttf", badge_din + "  •  MIRA EL FINAL", max_w=880, start_fs=36, min_fs=26)
            img = _dibujar_texto_gradiente(img, ((w - twsub) // 2, 1130), badge_din + "  •  MIRA EL FINAL", fsub, (255, 215, 160), (255, 165, 95), shadow_a=180)
            y_cur = 1180
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, twl = _ajustar_linea("BebasNeue-Regular.ttf", ln, max_w=940, start_fs=(148 if is_hi else 132), min_fs=72)
                if is_hi:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], glow_rgba=cfg_estilo["glow"], glow_r=24)
                else:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, (255, 255, 255), (218, 224, 235), glow_rgba=(255, 255, 255, 45), glow_r=12)
                y_cur += int(fsl * 0.90)

        elif layout_id == 3:
            # PRO 4 — Glassmorphism Real Coral (tercio inferior zona 1:1 para alternar ritmo)
            alto_g = 110 + len(lineas[:3]) * 78
            by1_low = max(1120, 1445 - alto_g)
            img = _dibujar_glass_panel(img, 66, by1_low, w - 66, by1_low + alto_g, badge_din, cfg_estilo["outline"], lineas, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], cfg_estilo["glow"])

        elif layout_id == 4:
            # PRO 5 — Cine Esmeralda / Neón (Bebas Neue gigante arriba + glow verde esmeralda)
            img = Image.alpha_composite(img, _gradiente_vertical(0, 940, 230, invertido=False))
            fsub, _, twsub = _ajustar_linea("Poppins-SemiBold.ttf", kicker_din, max_w=880, start_fs=28, min_fs=22)
            img = _dibujar_texto_gradiente(img, ((w - twsub) // 2, 458), kicker_din, fsub, (185, 255, 200), (75, 235, 140), shadow_a=170)
            y_cur = 502
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, twl = _ajustar_linea("BebasNeue-Regular.ttf", ln, max_w=940, start_fs=(146 if is_hi else 130), min_fs=72)
                if is_hi:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], glow_rgba=cfg_estilo["glow"], glow_r=22)
                else:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, (255, 255, 255), (220, 235, 225), glow_rgba=(255, 255, 255, 45), glow_r=12)
                y_cur += int(fsl * 0.90)

        elif layout_id == 5:
            # PRO 6 — Violeta Neón Luxury (Superior, Poppins ExtraBold + Glow Púrpura + Barra Luz)
            img = Image.alpha_composite(img, _gradiente_vertical(0, 920, 230, invertido=False))
            fk6, _, ktw6 = _ajustar_linea("Poppins-SemiBold.ttf", kicker_din, max_w=860, start_fs=28, min_fs=22)
            img = _dibujar_texto_gradiente(img, ((w - ktw6) // 2, 456), kicker_din, fk6, (230, 200, 255), (185, 115, 255), shadow_a=170)
            y_cur = 500
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, twl = _ajustar_linea("Poppins-ExtraBold.ttf", ln, max_w=940, start_fs=(98 if is_hi else 86))
                if is_hi:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], glow_rgba=cfg_estilo["glow"], glow_r=24)
                else:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, (255, 255, 255), (228, 220, 245), glow_rgba=(220, 160, 255, 55), glow_r=14)
                y_cur += int(fsl * 1.12)
            bar6 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(bar6).rounded_rectangle([w // 2 - 140, y_cur + 14, w // 2 + 140, y_cur + 24], radius=5, fill=cfg_estilo["outline"])
            img = Image.alpha_composite(img, bar6.filter(ImageFilter.GaussianBlur(10)))
            img = Image.alpha_composite(img, bar6)

        elif layout_id == 6:
            # PRO 7 — Blanco Editorial / Magazine Pro (Inferior + Barra Vertical Champán-Oro)
            img = Image.alpha_composite(img, _gradiente_vertical(980, h, 235, invertido=True))
            y_start_7 = 1170
            alto_7 = 56 + len(lineas[:3]) * 94
            ov7 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(ov7).rounded_rectangle([84, y_start_7, 96, min(1445, y_start_7 + alto_7)], radius=6, fill=cfg_estilo["outline"])
            img = Image.alpha_composite(img, ov7)
            f7k, _, _ = _ajustar_linea("Poppins-SemiBold.ttf", kicker_din, max_w=800, start_fs=28, min_fs=22)
            img = _dibujar_texto_gradiente(img, (124, y_start_7), kicker_din, f7k, (255, 232, 165), (225, 185, 95), shadow_a=160)
            y_cur = y_start_7 + 42
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, _ = _ajustar_linea("Poppins-ExtraBold.ttf", ln, max_w=860, start_fs=(88 if is_hi else 80))
                img = _dibujar_texto_gradiente(img, (124, y_cur), ln, fl, (255, 255, 255), (218, 224, 236), glow_rgba=(cfg_estilo["glow"] if is_hi else (255, 255, 255, 40)), glow_r=(18 if is_hi else 12))
                y_cur += int(fsl * 1.10)

        elif layout_id == 7:
            # PRO 8 — Glassmorphism Ámbar / Oro Oscuro (Superior Centrado, Vidrio Cálido)
            alto_g8 = 114 + len(lineas[:3]) * 78
            bx1, by1, bx2, by2 = 72, 466, w - 72, 466 + alto_g8
            patch8 = img.crop((bx1, by1, bx2, by2)).filter(ImageFilter.GaussianBlur(24))
            frosted8 = Image.alpha_composite(patch8, Image.new("RGBA", patch8.size, (26, 18, 10, 150)))
            rm8 = Image.new("L", patch8.size, 0)
            ImageDraw.Draw(rm8).rounded_rectangle([0, 0, patch8.size[0] - 1, patch8.size[1] - 1], radius=36, fill=255)
            sh8 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(sh8).rounded_rectangle([bx1, by1 + 14, bx2, by2 + 18], radius=36, fill=(0, 0, 0, 155))
            img = Image.alpha_composite(img, sh8.filter(ImageFilter.GaussianBlur(20)))
            img.paste(frosted8, (bx1, by1), rm8)
            ov8 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d8 = ImageDraw.Draw(ov8)
            d8.rounded_rectangle([bx1, by1, bx2, by2], radius=36, outline=(255, 215, 120, 115), width=2)
            d8.line([(bx1 + 50, by1 + 2), (bx2 - 50, by1 + 2)], fill=(255, 235, 175, 225), width=3)
            f_tag8 = _resolver_fuente("Poppins-SemiBold.ttf", 24)
            ttw8 = d8.textbbox((0, 0), badge_din, font=f_tag8)[2]
            d8.rounded_rectangle([(w - ttw8) // 2 - 26, by1 + 24, (w + ttw8) // 2 + 26, by1 + 64], radius=20, fill=cfg_estilo["outline"])
            d8.text(((w - ttw8) // 2, by1 + 29), badge_din, font=f_tag8, fill=(24, 16, 6, 255))
            img = Image.alpha_composite(img, ov8)
            y_cur = by1 + 82
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, twl = _ajustar_linea("Poppins-ExtraBold.ttf", ln, max_w=840, start_fs=(74 if is_hi else 68), min_fs=42)
                if is_hi:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], glow_rgba=cfg_estilo["glow"], glow_r=18, shadow_a=125)
                else:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, (255, 252, 242), (240, 228, 200), shadow_a=125)
                y_cur += int(fsl * 1.14)

        elif layout_id == 8:
            # PRO 9 — Póster Azul Eléctrico / Thriller (Superior, Bebas Neue Ultra-Tall + Glow Frío)
            img = Image.alpha_composite(img, _gradiente_vertical(0, 960, 235, invertido=False))
            fk9, _, ktw9 = _ajustar_linea("Poppins-SemiBold.ttf", kicker_din, max_w=860, start_fs=28, min_fs=22)
            img = _dibujar_texto_gradiente(img, ((w - ktw9) // 2, 454), kicker_din, fk9, (165, 225, 255), (70, 170, 255), shadow_a=170)
            y_cur = 498
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, twl = _ajustar_linea("BebasNeue-Regular.ttf", ln, max_w=940, start_fs=(150 if is_hi else 132), min_fs=72)
                if is_hi:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], glow_rgba=cfg_estilo["glow"], glow_r=26)
                else:
                    img = _dibujar_texto_gradiente(img, ((w - twl) // 2, y_cur), ln, fl, (255, 255, 255), (210, 228, 248), glow_rgba=(120, 205, 255, 55), glow_r=14)
                y_cur += int(fsl * 0.90)

        else:
            # PRO 10 — Serie Original / Split Carmesí (Inferior Izquierda + Barra Roja Glow)
            img = Image.alpha_composite(img, _gradiente_vertical(960, h, 245, invertido=True))
            y_start_10 = 1155
            alto_10 = 56 + len(lineas[:3]) * 96
            bar10 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(bar10).rounded_rectangle([78, y_start_10, 94, min(1445, y_start_10 + alto_10)], radius=8, fill=cfg_estilo["outline"])
            img = Image.alpha_composite(img, bar10.filter(ImageFilter.GaussianBlur(12)))
            img = Image.alpha_composite(img, bar10)
            ov10 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            f_n10 = _resolver_fuente("Poppins-SemiBold.ttf", 26)
            ImageDraw.Draw(ov10).text((120, y_start_10 + 1), f"{badge_din}  •  MIRA EL FINAL", font=f_n10, fill=(255, 115, 130, 245))
            img = Image.alpha_composite(img, ov10)
            y_cur = y_start_10 + 44
            for i, ln in enumerate(lineas[:3]):
                is_hi = (i == len(lineas[:3]) - 1)
                fl, fsl, _ = _ajustar_linea("Poppins-ExtraBold.ttf", ln, max_w=860, start_fs=(90 if is_hi else 80))
                if is_hi:
                    img = _dibujar_texto_gradiente(img, (118, y_cur), ln, fl, cfg_estilo["grad_top"], cfg_estilo["grad_bot"], glow_rgba=cfg_estilo["glow"], glow_r=22)
                else:
                    img = _dibujar_texto_gradiente(img, (118, y_cur), ln, fl, (255, 255, 255), (225, 225, 235), shadow_a=195)
                y_cur += int(fsl * 1.12)

        final_img = img.convert("RGB")
        final_img.save(cover_jpg, "JPEG", quality=random.randint(92, 96), optimize=True)
        print(f"  Portada V3.2 Studio [{cfg_estilo['name']} | layout={layout_id}] generada (t={t_captura:.2f}s): {os.path.basename(cover_jpg)}")
        return cover_jpg
    except Exception as e:
        print(f"  Aviso generando miniatura: {e}")
        return cover_jpg if os.path.exists(cover_jpg) else None


def generar_fondo_historia_hd(video_path, cover_path=None):
    """
    Genera un fondo vertical 9:16 (1080x1920) cinematográfico con desenfoque suave,
    viñeta oscura y un botón visual "VER REEL COMPLETO AQUÍ" para garantizar que
    todos los seguidores sepan exactamente dónde tocar.
    """
    src_input = cover_path if (cover_path and os.path.exists(cover_path)) else video_path
    if not src_input or not os.path.exists(src_input):
        return None
    out_bg = src_input + ".story_bg.jpg"
    is_video = str(src_input).lower().endswith(('.mp4', '.mov', '.mkv', '.webm'))
    cmd = [AUTO_REEL.FFMPEG, "-y"]
    if is_video:
        cmd.extend(["-ss", "1.0", "-i", src_input, "-vframes", "1"])
    else:
        cmd.extend(["-i", src_input])
    cmd.extend([
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5,drawbox=x=0:y=0:w=iw:h=ih:color=black@0.35:t=fill",
        out_bg
    ])
    rc, _ = AUTO_REEL.run(cmd, timeout=20)
    if rc == 0 and os.path.exists(out_bg) and os.path.getsize(out_bg) > 5000:
        # Dibujar cartel superior y botón interactivo "VER REEL COMPLETO AQUÍ"
        try:
            from PIL import Image, ImageDraw, ImageFont
            im = Image.open(out_bg).convert("RGB")
            draw = ImageDraw.Draw(im)

            font_path = "assets/arial.ttf"
            for f_cand in ["assets/segoeuib.ttf", "assets/impact.ttf", "assets/trebucbd.ttf", "assets/arial.ttf"]:
                if os.path.exists(f_cand):
                    font_path = f_cand
                    break

            try:
                font_pill = ImageFont.truetype(font_path, 40)
                font_top = ImageFont.truetype(font_path, 34)
            except Exception:
                font_pill = ImageFont.load_default()
                font_top = ImageFont.load_default()

            # 1. Cartel superior limpio (sin emojis que generen cuadritos [])
            txt_top = "NUEVO REEL COMPLETO"
            bbox_top = draw.textbbox((0, 0), txt_top, font=font_top)
            w_top = bbox_top[2] - bbox_top[0]
            x_top = (1080 - w_top) // 2
            draw.text((x_top, 110), txt_top, font=font_top, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))

            # 2. Botón inferior destacado: "VER REEL COMPLETO EN EL PERFIL"
            txt_pill = "VER REEL COMPLETO EN EL PERFIL"
            try:
                font_pill = ImageFont.truetype(font_path, 36)
            except Exception:
                pass
            bbox_pill = draw.textbbox((0, 0), txt_pill, font=font_pill)
            w_pill = bbox_pill[2] - bbox_pill[0]
            h_pill = bbox_pill[3] - bbox_pill[1]

            pill_w = w_pill + 80
            pill_h = h_pill + 40
            pill_x1 = (1080 - pill_w) // 2
            pill_y1 = 1580
            pill_x2 = pill_x1 + pill_w
            pill_y2 = pill_y1 + pill_h

            draw.rounded_rectangle([pill_x1, pill_y1, pill_x2, pill_y2], radius=24, fill=(215, 25, 45), outline=(255, 255, 255), width=4)
            draw.text(((1080 - w_pill) // 2, pill_y1 + 18), txt_pill, font=font_pill, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))

            im.save(out_bg, quality=95)
        except Exception as e_draw:
            print(f"  Aviso agregando texto al fondo de historia: {e_draw}")
        return out_bg
    return cover_path if (cover_path and os.path.exists(cover_path)) else None


def generar_teaser_historia(video_path, dur_seg=15.0):
    """
    Crea un video teaser de 15 segundos con audio optimizado a 1080x1920 para Historias de Instagram.
    Incluye cartel superior '★ NUEVO REEL DISPONIBLE ★' y botón inferior '▶ VER REEL COMPLETO AQUÍ ◀'.
    """
    if not video_path or not os.path.exists(video_path):
        return None
    teaser_path = video_path + ".teaser.mp4"
    overlay_path = video_path + ".overlay_story.png"
    t_clip = min(15.0, float(dur_seg) if dur_seg and float(dur_seg) > 5.0 else 15.0)

    try:
        # 1. Diseñar overlay gráfico transparente de 1080x1920 con tipografía nítida
        img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        font_path = os.path.join(ASSETS_DIR, "segoeuib.ttf")
        if not os.path.exists(font_path):
            font_path = os.path.join(ASSETS_DIR, "arialbd.ttf")
        if not os.path.exists(font_path) and os.name == "nt":
            font_path = r"C:\Windows\Fonts\arialbd.ttf"

        try:
            font_top = ImageFont.truetype(font_path, 38)
            font_bot = ImageFont.truetype(font_path, 36)
        except Exception:
            font_top = ImageFont.load_default()
            font_bot = ImageFont.load_default()

        # Placa superior limpia (sin símbolos que generen caracteres vacíos [])
        txt_top = "NUEVO REEL COMPLETO"
        bb_top = draw.textbbox((0, 0), txt_top, font=font_top)
        tw_top = bb_top[2] - bb_top[0]
        th_top = bb_top[3] - bb_top[1]
        bx0 = (1080 - tw_top) // 2 - 32
        by0 = 110
        bx1 = bx0 + tw_top + 64
        by1 = by0 + th_top + 24
        # Sombra suave
        draw.rounded_rectangle([bx0 + 2, by0 + 3, bx1 + 2, by1 + 3], radius=18, fill=(0, 0, 0, 140))
        # Placa oscura con borde dorado
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=18, fill=(15, 20, 35, 230), outline=(255, 215, 0, 255), width=3)
        draw.text(((1080 - tw_top) // 2, by0 + 10), txt_top, fill=(255, 235, 80, 255), font=font_top)

        # Botón inferior: VER REEL COMPLETO EN EL PERFIL
        txt_bot = "VER REEL COMPLETO EN EL PERFIL"
        bb_bot = draw.textbbox((0, 0), txt_bot, font=font_bot)
        tw_bot = bb_bot[2] - bb_bot[0]
        th_bot = bb_bot[3] - bb_bot[1]
        b_bx0 = (1080 - tw_bot) // 2 - 42
        b_by0 = 1585
        b_bx1 = b_bx0 + tw_bot + 84
        b_by1 = b_by0 + th_bot + 32
        # Sombra
        draw.rounded_rectangle([b_bx0 + 3, b_by0 + 4, b_bx1 + 3, b_by1 + 4], radius=26, fill=(0, 0, 0, 160))
        # Botón carmesí vivo con borde blanco
        draw.rounded_rectangle([b_bx0, b_by0, b_bx1, b_by1], radius=26, fill=(220, 25, 45, 240), outline=(255, 255, 255, 255), width=3)
        draw.text(((1080 - tw_bot) // 2, b_by0 + 14), txt_bot, fill=(255, 255, 255, 255), font=font_bot)

        img.save(overlay_path, "PNG")

        # 2. Cortar 15s con audio desde t=2.6s (evita encimar el cartel superior sobre el Hook inicial de 0-2.5s)
        dur_real = AUTO_REEL.get_duration(video_path) or 30.0
        t_start = 2.6 if dur_real >= 18.0 else 0.0
        t_clip = min(15.0, max(5.0, dur_real - t_start))

        filter_str = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2[base];"
            "[base][1:v]overlay=0:0[v]"
        )
        cmd = [
            AUTO_REEL.FFMPEG, "-y",
            "-i", video_path,
            "-i", overlay_path,
            "-ss", f"{t_start:.1f}",
            "-t", f"{t_clip:.1f}",
            "-filter_complex", filter_str,
            "-map", "[v]",
            "-map", "0:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-crf", "21",
            "-maxrate", "3500k", "-bufsize", "5500k",
            "-c:a", "aac", "-b:a", "128k",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            teaser_path
        ]
        rc, _ = AUTO_REEL.run(cmd, timeout=45)
        if rc == 0 and os.path.exists(teaser_path) and os.path.getsize(teaser_path) > 10000:
            # 3. Generar miniatura JPG para instagrapi con FFmpeg (evita depender de MoviePy en la nube)
            thumb_path = teaser_path + ".thumb.jpg"
            cmd_thumb = [
                AUTO_REEL.FFMPEG, "-y",
                "-ss", "0.5",
                "-i", teaser_path,
                "-vframes", "1",
                "-q:v", "2",
                thumb_path
            ]
            AUTO_REEL.run(cmd_thumb, timeout=10)
            return teaser_path
    except Exception as e:
        print(f"  Aviso generando teaser de historia: {e}")
    finally:
        if os.path.exists(overlay_path):
            try:
                os.remove(overlay_path)
            except Exception:
                pass
    return None


# ============================================================
#   BÚSQUEDA Y ANÁLISIS DE TIKTOK
# ============================================================

def preparar_cookies_tiktok_nube():
    env_cookies = os.environ.get("TIKTOK_COOKIES", "").strip()
    if env_cookies:
        os.makedirs(AUTO_REEL.REFS, exist_ok=True)
        with open(AUTO_REEL.COOKIES, "w", encoding="utf-8", newline="\n") as f:
            f.write(env_cookies + "\n")
        print("  Cookies de TikTok cargadas desde variable de entorno.")


def obtener_videos_recientes(max_videos=15, user_url=None, channel_id=None, min_dur_sec=30):
    u_url = (user_url if user_url is not None else TIKTOK_USER_URL).strip()
    c_id = (channel_id if channel_id is not None else TIKTOK_CHANNEL_ID).strip()

    # 1) Intento ultrarrápido con TikWM API (tarda 1-2s en la nube y trae duración para filtrar >= 30s)
    m_user = re.search(r"tiktok\.com/@([A-Za-z0-9_.-]+)", u_url)
    if m_user:
        tk_handle = m_user.group(1)
        try:
            r = requests.post(
                "https://www.tikwm.com/api/user/posts",
                data={"unique_id": f"@{tk_handle}", "count": str(max(max_videos, 20))},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15,
            )
            posts = ((r.json() or {}).get("data") or {}).get("videos") or []
            videos_tkwm = []
            for p in posts:
                vid_id = str(p.get("video_id") or p.get("id") or "").strip()
                dur_v = int(p.get("duration") or 0)
                if not vid_id:
                    continue
                if min_dur_sec and dur_v > 0 and dur_v < min_dur_sec:
                    continue
                videos_tkwm.append({
                    "id": vid_id,
                    "url": f"https://www.tiktok.com/@{tk_handle}/video/{vid_id}",
                    "description": (p.get("title") or "").strip(),
                    "timestamp": int(p.get("create_time") or 0),
                    "duration": dur_v,
                })
            if videos_tkwm:
                print(f"  [TikWM] Se encontraron {len(videos_tkwm)} videos válidos (>={min_dur_sec}s) en @{tk_handle}.")
                return videos_tkwm[:max_videos]
        except Exception as e:
            print(f"  Aviso TikWM user/posts: {e}")

    targets = []
    if c_id:
        targets.append(f"tiktokuser:{c_id}")
    if u_url:
        targets.append(u_url)

    for target in targets:
        for usar_cookies in ([False, True] if os.path.exists(AUTO_REEL.COOKIES) else [False]):
            cmd = [
                sys.executable, "-m", "yt_dlp",
                "--flat-playlist",
                "--playlist-end", str(max_videos),
                "--dump-json",
            ]
            if usar_cookies:
                cmd += ["--cookies", AUTO_REEL.COOKIES]
            cmd.append(target)

            tag_c = "con cookies" if usar_cookies else "sin cookies"
            print(f"  Consultando perfil de TikTok ({target[:35]}... {tag_c})...")
            rc, out = AUTO_REEL.run(cmd, timeout=120)
            videos = []
            for line in out.splitlines():
                line = line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    obj = json.loads(line)
                    vid_id = str(obj.get("id") or "").strip()
                    if not vid_id:
                        continue
                    url = obj.get("webpage_url") or obj.get("url") or f"https://www.tiktok.com/@helloword.visuals/video/{vid_id}"
                    desc = (obj.get("description") or obj.get("title") or "").strip()
                    ts = obj.get("timestamp") or 0
                    videos.append({
                        "id": vid_id,
                        "url": url,
                        "description": desc,
                        "timestamp": ts,
                    })
                except Exception:
                    continue

            if videos:
                print(f"  Se encontraron {len(videos)} videos recientes en el perfil.")
                return videos

    print("  Usando navegador Playwright de respaldo para leer el perfil de TikTok...")
    try:
        from playwright.sync_api import sync_playwright
        videos_pw = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 800},
            )
            page = context.new_page()

            def interceptar_item_list(response):
                if "/api/post/item_list" in response.url and response.status == 200:
                    try:
                        data = response.json()
                        for item in data.get("itemList", []):
                            vid_id = str(item.get("id") or "").strip()
                            if vid_id and not any(v["id"] == vid_id for v in videos_pw):
                                videos_pw.append({
                                    "id": vid_id,
                                    "url": f"https://www.tiktok.com/@helloword.visuals/video/{vid_id}",
                                    "description": (item.get("desc") or "").strip(),
                                    "timestamp": int(item.get("createTime") or 0),
                                })
                    except Exception:
                        pass

            page.on("response", interceptar_item_list)
            page.goto(TIKTOK_USER_URL, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(6000)
            browser.close()

        if videos_pw:
            print(f"  Se encontraron {len(videos_pw)} videos recientes mediante Playwright.")
            return videos_pw[:max_videos]
    except Exception as e:
        print(f"  Aviso en respaldo Playwright: {e}")

    return []


def obtener_info_video_directo(url):
    m = re.search(r"/video/(\d+)", url)
    vid_id = m.group(1) if m else str(int(time.time()))

    # En la nube (GitHub Actions), consultar primero TikWM API (tarda 1 segundo frente a los 15s de yt-dlp)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        try:
            r = requests.post(
                "https://www.tikwm.com/api/",
                data={"url": url, "hd": "1"},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15,
            )
            info = (r.json() or {}).get("data") or {}
            if info:
                p_url = info.get("hdplay") or info.get("play") or info.get("wmplay") or ""
                if p_url.startswith("/"):
                    p_url = "https://www.tikwm.com" + p_url
                return {
                    "id": str(info.get("id") or vid_id),
                    "url": url,
                    "description": (info.get("title") or "").strip(),
                    "timestamp": int(info.get("create_time") or time.time()),
                    "play_url": p_url,
                }
        except Exception:
            pass

    for usar_cookies in ([False, True] if os.path.exists(AUTO_REEL.COOKIES) else [False]):
        cmd = [sys.executable, "-m", "yt_dlp", "--dump-json", "--no-playlist"]
        if usar_cookies:
            cmd += ["--cookies", AUTO_REEL.COOKIES]
        cmd.append(url)
        rc, out = AUTO_REEL.run(cmd, timeout=60)
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    obj = json.loads(line)
                    return {
                        "id": str(obj.get("id") or vid_id),
                        "url": obj.get("webpage_url") or url,
                        "description": (obj.get("description") or obj.get("title") or "").strip(),
                        "timestamp": obj.get("timestamp") or int(time.time()),
                    }
                except Exception:
                    pass

    # Respaldo con TikWM API para extraer título/descripción si yt-dlp fue bloqueado
    try:
        r = requests.post(
            "https://www.tikwm.com/api/",
            data={"url": url, "hd": "1"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20,
        )
        info = (r.json() or {}).get("data") or {}
        if info:
            p_url = info.get("hdplay") or info.get("play") or info.get("wmplay") or ""
            if p_url.startswith("/"):
                p_url = "https://www.tikwm.com" + p_url
            return {
                "id": str(info.get("id") or vid_id),
                "url": url,
                "description": (info.get("title") or "").strip(),
                "timestamp": int(info.get("create_time") or time.time()),
                "play_url": p_url,
            }
    except Exception:
        pass

    # Respaldo 2 con LoveTik API si TikWM también falló
    try:
        r_lt = requests.post(
            "https://lovetik.com/api/ajax/search",
            data={"query": url},
            headers={"User-Agent": "Mozilla/5.0", "Origin": "https://lovetik.com", "Referer": "https://lovetik.com/"},
            timeout=15,
        )
        info_lt = r_lt.json() or {}
        if info_lt.get("desc") or info_lt.get("vid"):
            p_lt = next(
                (x.get("a") for x in (info_lt.get("links") or []) if x.get("a") and "mp3" not in str(x.get("t", "")).lower()),
                ""
            )
            return {
                "id": str(info_lt.get("vid") or vid_id),
                "url": url,
                "description": (info_lt.get("desc") or "").strip(),
                "timestamp": int(time.time()),
                "play_url": p_lt,
            }
    except Exception:
        pass

    return {
        "id": vid_id,
        "url": url,
        "description": "",
        "timestamp": int(time.time()),
    }


def formatear_hook_dos_lineas(texto_limpio):
    if "|" in texto_limpio:
        return "|".join(p.strip().upper() for p in texto_limpio.split("|") if p.strip())
    palabras = texto_limpio.upper().split()
    if not palabras:
        return DEFAULT_HOOK_FALLBACK
    texto_unido = " ".join(palabras)
    if len(texto_unido) <= 22 or len(palabras) <= 3:
        return texto_unido

    palabras_colgantes = {"POR", "DE", "PARA", "EN", "CON", "QUE", "A", "Y", "O", "UN", "UNA", "EL", "LA", "LOS", "LAS", "DEL", "AL", "SU", "SUS", "ERA", "ES", "FUE"}
    mejor_corte = len(palabras) // 2
    menor_dif = 999
    for i in range(1, len(palabras)):
        l1 = " ".join(palabras[:i])
        l2 = " ".join(palabras[i:])
        dif = abs(len(l1) - len(l2))
        if palabras[i - 1] in palabras_colgantes:
            dif += 6
        if dif < menor_dif:
            menor_dif = dif
            mejor_corte = i

    return f"{' '.join(palabras[:mejor_corte])}|{' '.join(palabras[mejor_corte:])}"


import concurrent.futures
_IA_BG_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=3)
_IA_PRECALC_COMMENT = {}


def analizar_descripcion_tiktok(raw_desc, series_counts, custom_hook="", hashtags_cuenta=None, semilla="", cuenta_id=""):
    from hook_utils import generar_hook_inteligente, limpiar_texto_descripcion, generar_copy_reel_con_gemini, generar_comentario_con_gemini

    hashtags_base = hashtags_cuenta if hashtags_cuenta else DEFAULT_HASHTAGS
    texto_limpio = limpiar_texto_descripcion(raw_desc)

    # Seguridad: si el custom_hook viene con la etiqueta de interfaz, descartarlo para leer el título real
    if custom_hook and any(w in custom_hook.lower() for w in ("automático", "automatico", "inteligente")):
        custom_hook = ""

    if custom_hook:
        serie_base = custom_hook.replace("|", " ").strip().upper()
        hook_txt = formatear_hook_dos_lineas(custom_hook)
    else:
        hook_auto, origen_hook = generar_hook_inteligente(raw_desc, semilla=semilla)
        print(f"  Hook inteligente ({origen_hook}): {hook_auto}")
        serie_base = hook_auto.replace("|", " ").strip().upper()
        hook_txt = formatear_hook_dos_lineas(hook_auto)
        if origen_hook != "descripcion":
            texto_limpio = hook_auto.replace("|", " ").capitalize()

    clave_serie = serie_base.lower()
    parte_num = series_counts.get(clave_serie, 0) + 1

    m_parte = re.search(r"\bparte?\s*(\d+)\b", texto_limpio, re.IGNORECASE)
    es_final = bool(re.search(r"\b(final|desenlace|termina|completa|completo)\b", raw_desc + " " + texto_limpio, re.IGNORECASE))
    tiene_partes = bool(m_parte) and not es_final
    if m_parte:
        parte_num = int(m_parte.group(1))
    else:
        parte_num = 1

    # Lanzar generación de Copy SEO y Auto-Comentario con Gemini IA en segundo plano (0s de espera mientras descarga y renderiza)
    future_copy = _IA_BG_POOL.submit(
        generar_copy_reel_con_gemini,
        raw_desc,
        hook=hook_txt,
        cuenta_id=cuenta_id,
        hashtags_base=hashtags_base,
    )
    _IA_PRECALC_COMMENT[cuenta_id or "default"] = _IA_BG_POOL.submit(
        generar_comentario_con_gemini,
        raw_desc,
        hook=hook_txt,
        parte_num=parte_num,
        tiene_partes=tiene_partes,
        cuenta_id=cuenta_id,
    )
    serie_archivo = re.sub(r'[<>:"/\\|?*]', "", serie_base)[:40].strip() or "HISTORIA"

    return {
        "serie_key": clave_serie,
        "serie_archivo": serie_archivo,
        "parte": parte_num,
        "tiene_partes": tiene_partes,
        "hook": hook_txt,
        "caption_ig": f"🎬 {hook_txt.replace('|', ' ').capitalize()}.\n\n{' '.join(hashtags_base[:4])}",
        "caption_future": future_copy,
    }


# ============================================================
#   SUBIDA A INSTAGRAM CON PORTADA (MEJORA 4)
# ============================================================

def extraer_sessionid_de_archivo(ruta):
    if not os.path.exists(ruta):
        return None
    try:
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            contenido = f.read()
        for line in contenido.splitlines():
            if "sessionid" in line and not line.strip().startswith("#"):
                partes = line.strip().split("\t")
                if len(partes) >= 7 and partes[5] == "sessionid":
                    return urllib.parse.unquote(partes[6].strip())
        m = re.search(r"sessionid\s*[=\t:]\s*([^\s;]+)", contenido)
        if m:
            return urllib.parse.unquote(m.group(1).strip())
    except Exception:
        pass
    return None


def obtener_credenciales_ig(secret_env_name="IG_SESSIONID", historial=None, cuenta_id="frutnovelas776"):
    sid = os.environ.get(secret_env_name, "").strip()
    if sid:
        sid = urllib.parse.unquote(sid)
    if not sid and historial is not None:
        sid = (historial.get("ig_sessions") or {}).get(cuenta_id, "").strip()
    if not sid and secret_env_name == "IG_SESSIONID":
        sid = extraer_sessionid_de_archivo(COOKIES_IG_LOCAL) or extraer_sessionid_de_archivo(COOKIES_IG_ALT)
    user = os.environ.get("IG_USERNAME", "").strip()
    pwd = os.environ.get("IG_PASSWORD", "").strip()
    settings_json = os.environ.get("IG_SETTINGS_JSON", "").strip()
    return sid, user, pwd, settings_json


def generar_comentario_viral(parte_num=1, custom_comment="", tiene_partes=False, hook="", raw_desc="", cuenta_id=""):
    """
    Genera un comentario altamente interactivo y 100% relevante al video:
    - Primero intenta generar con Google Gemini IA analizando la descripción, gancho y nicho de la cuenta (ej: reflexiones cristianas).
    - Si no hay IA o falla, utiliza plantillas contextuales coherentes con la temática de la cuenta.
    - Respeta si la historia es completa (no promete Parte 2 falsamente) o serializada.
    """
    import random
    from hook_utils import generar_comentario_con_gemini, limpiar_texto_descripcion

    # 1) Intentar obtener de la tarea en segundo plano ya pre-calculada o generar con Google Gemini IA
    try:
        fut_pre = _IA_PRECALC_COMMENT.pop(cuenta_id or "default", None) or _IA_PRECALC_COMMENT.pop("default", None)
        gemini_comentario = fut_pre.result(timeout=8) if fut_pre else generar_comentario_con_gemini(raw_desc, hook=hook, parte_num=parte_num, tiene_partes=tiene_partes, cuenta_id=cuenta_id)
        if gemini_comentario and len(gemini_comentario) >= 15:
            print(f"  🤖 Auto-comentario generado con Gemini IA ({cuenta_id}): {gemini_comentario}")
            return gemini_comentario
    except Exception as e:
        print(f"  [Auto-Comentario IA] Fallback a plantillas contextuadas: {e}")

    parte_num = int(parte_num or 1)
    sig_parte = parte_num + 1

    # 2) Fallback Contextual por Nicho
    es_biblia = any(k in (cuenta_id or "").lower() for k in ["biblia", "cristian", "dios", "fe", "reflexion", "amen"])

    if es_biblia:
        plantillas = [
            "Que esta palabra les dé mucha paz hoy. Amén 🙏",
            "A veces Dios permite pruebas para enseñarnos algo más grande. Un abrazo a todos ❤️",
            "Un recordatorio que necesitaba escuchar hoy... Dios los bendiga ✨",
            "La fe mueve montañas cuando más lo necesitamos. Amén 🙏✨",
            "Dios nunca llega tarde ni temprano, siempre a tiempo. Bendiciones a todos 🙏",
            "Que Dios guarde a sus familias en este día. Amén ❤️"
        ]
    elif not tiene_partes:
        plantillas = [
            "Confirmamos que lo del final nadie se lo esperaba? 😂",
            "No sé si ponerme de un lado o del otro sinceramente 💀",
            "Díganme que no fui el único que se quedó pensando en lo que pasó al final 👀",
            "Yo en su lugar creo que no habría aguantado tanto jajaja",
            "El que notó el detalle del principio entendió todo 😂",
            "Digan lo que quieran pero al final tenía razón 😂",
            "Qué opinan ustedes de cómo terminó todo? 🤔",
            "El verdadero giro inesperado al final 😳",
            "Sinceramente me dejó pensando...",
            "A ver quién es el primero que adivina qué pasó ahí 😂"
        ]
    elif parte_num == 1:
        plantillas = [
            "Ya estoy terminando de editar la siguiente parte, en un rato la subo 👀",
            "La que se viene ahora está todavía más fuerte jajaja 😂",
            "Qué creen que pase ahora? 👀 En un rato subo la continuación",
            "No se imaginan lo que pasa en la siguiente parte 😳",
            "Terminando de cargar la continuación, atentos que ya casi sale 🔥"
        ]
    else:
        plantillas = [
            "Esto se puso todavía más intenso de lo que esperaba 😳",
            "Quién más se quedó con la intriga al final? 👀",
            "Ya casi tengo lista la continuación, un momento y la subo 🙏",
            "Ustedes qué habrían hecho en ese momento? 😂",
            "El final de esta parte me dejó sin palabras 💀"
        ]

    default_antiguo = "¿Qué harías tú en su lugar? 😱👇 Sígueme porque ya estoy subiendo la siguiente parte 🔥"
    if custom_comment and (custom_comment.strip() == default_antiguo.strip() or custom_comment.strip().lower() in ("auto", "dinamico", "dinámico")):
        return random.choice(plantillas)

    if custom_comment and "{parte}" in custom_comment.lower():
        if tiene_partes:
            return custom_comment.replace("{parte}", f"PARTE {sig_parte}").replace("{sig}", str(sig_parte))
        else:
            return random.choice(plantillas)

    if custom_comment and custom_comment.strip() != default_antiguo.strip() and random.random() < 0.4:
        return custom_comment

    return random.choice(plantillas)


def huella_video(src, dur):
    """Huella perceptual (dHash 8x8 de 3 fotogramas) con FFmpeg. Gratis, sin librerías extra."""
    import subprocess
    huellas = []
    for frac in (0.15, 0.5, 0.85):
        t = max(0.0, dur * frac)
        try:
            r = subprocess.run(
                [AUTO_REEL.FFMPEG, "-v", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1",
                 "-vf", "scale=9:8:flags=area,format=gray", "-f", "rawvideo", "-"],
                capture_output=True, timeout=60,
            )
            px = r.stdout
            if len(px) < 72:
                continue
            bits = 0
            for fila in range(8):
                for col in range(8):
                    bits = (bits << 1) | (1 if px[fila * 9 + col] > px[fila * 9 + col + 1] else 0)
            huellas.append(bits)
        except Exception:
            pass
    return huellas


def buscar_duplicado(historial, huellas):
    """Devuelve la entrada previa si el video es casi idéntico (promedio <=5 bits y máximo <=12 por fotograma)."""
    if len(huellas) < 3:
        return None
    for prev in historial.get("huellas_videos", []):
        hp = prev.get("h") or []
        if len(hp) != len(huellas):
            continue
        dists = [bin(a ^ b).count("1") for a, b in zip(huellas, hp)]
        if sum(dists) / len(dists) <= 5 and max(dists) <= 12:
            historial["duplicates_blocked"] = int(historial.get("duplicates_blocked", 0)) + 1
            return prev
    return None


def pausar_cuenta(historial, cuenta_id, horas=24):
    """Pausa una cuenta en el piloto automático (tras challenge/sesión caída). Se limpia sola o con /login."""
    if historial is None:
        return
    historial.setdefault("pausa_cuentas", {})[cuenta_id] = time.time() + horas * 3600
    try:
        guardar_historial(historial)
    except Exception:
        pass


def verificar_escudos_antiban(cid, cfg_c, historial, granja, chat_id_tg=None):
    """
    Evalúa los 4 escudos anti-ban ANTES de descargar o renderizar:
    1) Cuenta pausada 24h (pausa_cuentas)
    2) Cooldown por cuenta (min_gap_min, default 90 min)
    3) Cooldown global de IP compartida (12 min entre cuentas distintas)
    4) Límite diario por cuenta (max_posts_dia, default 3/día)
    Devuelve (True, "") si puede subir, o (False, mensaje_telegram) si debe frenar.
    """
    nombre_c = cfg_c.get("nombre", "@" + cid)
    ahora = time.time()

    # 1) Pausa de seguridad 24h tras rechazo/sesión caída
    try:
        pausa_ts = float(((historial or {}).get("pausa_cuentas") or {}).get(cid, 0) or 0)
        if pausa_ts > ahora:
            horas_rest = max(1, int((pausa_ts - ahora + 3599) // 3600))
            return False, (
                f"⏸️ <b>Escudo Anti-Ban: {nombre_c} está en pausa de seguridad</b> (~{horas_rest}h restantes).\n\n"
                f"Evito volver a golpear Instagram con una sesión fallida.\n"
                f"👉 Renueva la sesión con <code>RENOVAR_SESION_PROXY.bat</code> (o <code>/sesion {cid} ...</code>) para reactivarla al instante."
            )
    except Exception:
        pass

    # 2) Cooldown estricto por cuenta (90 min por defecto)
    last_uploads = (historial or {}).get("last_upload_by_account") or {}
    min_gap_min = int(cfg_c.get("min_gap_min") or 90)
    last_ts = last_uploads.get(cid)
    if last_ts and min_gap_min > 0:
        try:
            elapsed = ahora - float(last_ts)
            if 0 <= elapsed < min_gap_min * 60:
                mins_pasados = max(1, int(elapsed // 60))
                mins_restantes = max(1, int((min_gap_min * 60 - elapsed + 59) // 60))
                return False, (
                    f"⏳ <b>Escudo Anti-Ban activado en {nombre_c}</b>\n\n"
                    f"Esta cuenta subió un Reel hace <b>{mins_pasados} min</b>.\n"
                    f"Espera <b>{mins_restantes} min más</b> (mínimo {min_gap_min} min entre Reels) "
                    f"o súbelo a otra de tus cuentas para evitar alertas de ráfaga."
                )
        except Exception:
            pass

    # 3) Cooldown global de IP compartida (mínimo 12 min entre cuentas distintas)
    last_global_ts = (historial or {}).get("last_global_upload_ts")
    last_global_cid = (historial or {}).get("last_global_upload_cid")
    if last_global_ts and last_global_cid and last_global_cid != cid:
        try:
            gap_global = ahora - float(last_global_ts)
            if 0 <= gap_global < 720:
                mins_g_pasados = max(1, int(gap_global // 60))
                mins_g_rest = max(1, int((720 - gap_global + 59) // 60))
                nom_otra = (granja.get(last_global_cid) or {}).get("nombre", "@" + last_global_cid)
                return False, (
                    f"🛡️ <b>Protección de IP Compartida activada</b>\n\n"
                    f"Acabas de subir a <b>{nom_otra}</b> hace solo <b>{mins_g_pasados} min</b>.\n"
                    f"Para proteger tu IP residencial de Instagram, espera <b>{mins_g_rest} min más</b> antes de publicar en {nombre_c}.\n\n"
                    f"<i>(Publicar en varias cuentas al mismo tiempo desde una sola IP alerta a los filtros de granjas de Meta).</i>"
                )
        except Exception:
            pass

    # 4) Límite diario estricto por cuenta (máximo absoluto 3 Reels/día; solo el Admin 8804356608 en modo manual puede subir más)
    es_admin_manual = (
        str(chat_id_tg or os.environ.get("CHAT_ID", "")).strip() == "8804356608"
        and "--auto-diario" not in sys.argv
    )
    max_dia = min(3, int(cfg_c.get("max_posts_dia") or 3))
    from datetime import timezone as _tz_cd, timedelta as _td_cd
    ahora_ny = datetime.now(_tz_cd.utc) + _td_cd(hours=-5)
    hoy_local = ahora_ny.date()
    posts_hoy_cuenta = 0
    for h in ((historial or {}).get("history") or []):
        if cid not in (h.get("accounts") or []) or not h.get("ig_link"):
            continue
        if "SOLO_ENTREGA_TELEGRAM" in str(h.get("ig_link") or ""):
            continue
        try:
            dt_h = datetime.strptime(str(h.get("date", "")), "%Y-%m-%d %H:%M:%S")
            # Si una entrada antigua fue guardada en UTC (mayor a la hora actual NY + 2h), convertir a UTC-5
            if dt_h > ahora_ny.replace(tzinfo=None) + _td_cd(hours=2):
                dt_h = dt_h + _td_cd(hours=-5)
            if dt_h.date() == hoy_local:
                posts_hoy_cuenta += 1
        except Exception:
            if str(h.get("date", "")).startswith(hoy_local.isoformat()):
                posts_hoy_cuenta += 1
    if posts_hoy_cuenta >= max_dia and not es_admin_manual:
        return False, (
            f"🛡️ <b>Escudo Anti-Ban en {nombre_c}</b>\n\n"
            f"Esta cuenta ya alcanzó el límite seguro de <b>{max_dia} Reels hoy</b> ({posts_hoy_cuenta}/{max_dia}).\n"
            f"Prueba mañana o súbelo a otra de tus cuentas."
        )

    return True, ""


def subir_reel_instagram(video_path, caption, cover_path=None, historial=None, cuenta_id="cuenta1", cfg_cuenta=None, chat_id_override=None, parte_num=1, tiene_partes=False, hook="", raw_desc=""):
    """
    Sube el Reel a la cuenta indicada de la granja reutilizando de forma aislada
    su teléfono virtual (device), proxy opcional y su huella persistente en historial_bot.json.
    """
    from instagrapi import Client

    cfg_cuenta = cfg_cuenta or {}
    nombre_cuenta = cfg_cuenta.get("nombre") or f"@{cuenta_id}"
    secret_name = cfg_cuenta.get("secret_sessionid") or "IG_SESSIONID"
    device_cfg = cfg_cuenta.get("device") or IG_DEVICE
    proxy_env_name = secret_name.replace("IG_SESSIONID", "IG_PROXY")
    proxy_url = (cfg_cuenta.get("proxy") or os.environ.get(proxy_env_name, "") or os.environ.get("IG_PROXY", "") or "").strip() or None
    chat_id_tg = chat_id_override or cfg_cuenta.get("owner_chat_id") or (historial or {}).get("telegram_chat_id")

    sid, user, pwd, settings_json = obtener_credenciales_ig(secret_name, historial=historial, cuenta_id=cuenta_id)
    if not sid and not (user and pwd):
        msg_err = f"🔑 [{nombre_cuenta}] Falta configurar el Secret `{secret_name}` en tu GitHub Secrets."
        print(f"  {msg_err}")
        enviar_mensaje_telegram(chat_id_tg, msg_err)
        return False

    # Regla estricta Anti-Ban: NUNCA tocar Instagram sin proxy residencial configurado
    if not proxy_url:
        msg_no_proxy = (
            f"🚨 <b>BLOQUEO ANTI-BAN en {nombre_cuenta}</b>\n\n"
            f"No hay proxy residencial configurado para esta cuenta. "
            f"Subida abortada para evitar conectar desde la IP de datacenter de GitHub."
        )
        print(f"  [{cuenta_id}] {msg_no_proxy}")
        enviar_mensaje_telegram(chat_id_tg, msg_no_proxy)
        return False

    try:
        r_px = requests.get("https://ipinfo.io/ip", proxies={"http": proxy_url, "https": proxy_url}, timeout=6)
        if r_px.status_code != 200:
            raise RuntimeError(f"HTTP {r_px.status_code}")
    except Exception as e_px:
        msg_px_err = (
            f"🌐 <b>Proxy residencial caído o rechazado en {nombre_cuenta}</b>\n\n"
            f"No se tocó Instagram (tu cuenta está 100% intacta y sin pausa).\n"
            f"Detalle: <code>{str(e_px)[:150]}</code>"
        )
        print(f"  [{cuenta_id}] {msg_px_err}")
        enviar_mensaje_telegram(chat_id_tg, msg_px_err)
        return False

    # Modo Blindaje Anti-Baneo: pausas humanas más lentas (3.5s - 7.0s) entre peticiones de API
    cl = Client(delay_range=[3.5, 7.0], proxy=proxy_url)

    def _limpiar_headers_instagrapi(hdr_dict):
        from collections.abc import MutableMapping
        if not isinstance(hdr_dict, MutableMapping):
            return hdr_dict
        # 1. Eliminar hashes HMAC estáticos falsos del autor de instagrapi
        for k_fake in ("IG-U-IG-DIRECT-REGION-HINT", "IG-U-SHBID", "IG-U-SHBTS"):
            hdr_dict.pop(k_fake, None)
        if "01f7f627f9ae4ce2874b2e04463efdb1" in str(hdr_dict.get("IG-U-RUR", "")):
            if cl.ig_u_rur and "01f7f627f9ae4ce2874b2e04463efdb1" not in str(cl.ig_u_rur):
                hdr_dict["IG-U-RUR"] = str(cl.ig_u_rur)
            else:
                hdr_dict.pop("IG-U-RUR", None)
        # 2. Reemplazar Nav-Chain fijo de self_following por flujo real de subida de Reel
        if "self_following" in str(hdr_dict.get("X-IG-Nav-Chain", "")):
            hdr_dict["X-IG-Nav-Chain"] = (
                "MainFeedFragment:feed_timeline:1,"
                "ClipsCreationFragment:clips_creation:2,"
                "ClipsShareSheetFragment:clips_share_sheet:3"
            )
        # 3. No enviar X-MID vacío/None
        if not hdr_dict.get("X-MID") or str(hdr_dict.get("X-MID")) == "None":
            hdr_dict.pop("X-MID", None)
        # 4. Limpiar provenance_metadata "EXTERNAL" en X-Instagram-Rupload-Params
        rupload_raw = hdr_dict.get("X-Instagram-Rupload-Params")
        if rupload_raw and "EXTERNAL" in str(rupload_raw):
            try:
                rup_obj = json.loads(rupload_raw)
                rup_obj.pop("provenance_metadata", None)
                hdr_dict["X-Instagram-Rupload-Params"] = json.dumps(rup_obj)
            except Exception:
                pass
        return hdr_dict

    _orig_priv_headers = cl.private_headers
    def _clean_private_headers(headers=None):
        h_out = _limpiar_headers_instagrapi(_orig_priv_headers(headers=headers))
        _limpiar_headers_instagrapi(cl.private.headers)
        return h_out
    cl.private_headers = _clean_private_headers

    # Interceptar cl.private.get y cl.private.post para limpiar cl.private.headers (que _send_private_request pisa con base_headers)
    _orig_priv_get = cl.private.get
    def _clean_private_get(url, headers=None, **kw):
        _limpiar_headers_instagrapi(cl.private.headers)
        if isinstance(headers, dict):
            headers = _limpiar_headers_instagrapi(dict(headers))
        return _orig_priv_get(url, headers=headers, **kw)
    cl.private.get = _clean_private_get

    # Interceptar /upload_settings/ para eliminar la firma "ig_dummy" y codecs nulos de instagrapi
    _orig_priv_post = cl.private.post
    def _clean_private_post(url, data=None, headers=None, **kw):
        _limpiar_headers_instagrapi(cl.private.headers)
        if "/upload_settings/" in str(url) and isinstance(data, str) and "ig_dummy" in data:
            try:
                us_obj = json.loads(data)
                props = us_obj.get("upload_setting_properties") or {}
                net = props.get("network")
                if isinstance(net, dict):
                    net["download_latency_connection_quality"] = "EXCELLENT"
                    net["network_connection_name"] = "WIFI"
                    net["download_bandwidth_connection_quality"] = "EXCELLENT"
                vid = props.get("video")
                if isinstance(vid, dict):
                    vid["source_video_codec"] = "h264"
                    vid["audio_codec_type"] = "mp4a.40.2"
                    vid["audio_bit_rate_bps"] = 128000
                    f_bytes = int(vid.get("video_original_file_size") or 0)
                    dur_ms = max(1000, int(vid.get("video_duration_milliseconds") or 30000))
                    if f_bytes > 0:
                        vid["video_bit_rate_bps"] = max(800000, int((f_bytes * 8 * 1000) / dur_ms) - 128000)
                    else:
                        vid["video_bit_rate_bps"] = 2850000
                data = json.dumps(us_obj)
                new_len = str(len(data.encode("utf-8")))
                if isinstance(headers, dict):
                    headers = dict(headers)
                    headers["Content-Length"] = new_len
                    headers["X-Entity-Length"] = new_len
            except Exception:
                pass
        if isinstance(headers, dict):
            headers = _limpiar_headers_instagrapi(dict(headers))
        return _orig_priv_post(url, data=data, headers=headers, **kw)
    cl.private.post = _clean_private_post

    try:
        cl.set_device(dict(device_cfg))
    except Exception:
        pass

    # Huella de celular permanente por cuenta: nunca se resetea aunque cambie el sessionid
    identities = (historial.get("ig_identities") or {}) if historial is not None else {}
    identidad_restaurada = False
    ig_saved = {}
    if historial is not None:
        ig_saved = identities.get(cuenta_id) or (historial.get("ig_identity") if cuenta_id in ("cuenta1", "frutnovelas776") else {}) or {}
        if isinstance(ig_saved, dict) and ig_saved.get("settings"):
            try:
                saved_st = dict(ig_saved["settings"])
                saved_st["country"] = "US"
                saved_st["country_code"] = 1
                saved_st["locale"] = "es_ES"
                saved_st["timezone_offset"] = -18000
                saved_st["timezone_name"] = "America/New_York"
                cl.set_settings(saved_st)
                identidad_restaurada = True
                dev_m = (saved_st.get("device_settings") or {}).get("model") or device_cfg.get("model", "Android")
                dev_aid = (saved_st.get("uuids") or {}).get("android_device_id", "")
                print(f"  [{cuenta_id}] 📱 Huella fija de celular restaurada ({dev_m} | {dev_aid}).")
            except Exception as e_id:
                print(f"  [{cuenta_id}] Aviso restaurando huella fija: {e_id}")
    if not identidad_restaurada and settings_json:
        try:
            cl.set_settings(json.loads(settings_json))
        except Exception:
            pass

    # Alinear país con IP Verizon US, idioma español y zona horaria real (America/New_York UTC-5)
    try:
        cl.set_country("US")
        cl.set_country_code(1)
        cl.set_locale("es_ES")
        cl.set_timezone_offset(-18000, timezone_name="America/New_York")
        cl.settings["country"] = "US"
        cl.settings["country_code"] = 1
        cl.settings["locale"] = "es_ES"
        cl.settings["timezone_offset"] = -18000
        cl.settings["timezone_name"] = "America/New_York"
    except Exception:
        pass

    def _guardar_huella_completa(sid_val):
        if historial is None or not sid_val:
            return
        try:
            st_now = cl.get_settings()
            keys_keep = (
                "uuids", "mid", "ig_u_rur", "ig_www_claim",
                "device_settings", "user_agent",
                "country", "country_code", "locale",
                "timezone_offset", "timezone_name"
            )
            st_clean = {k: v for k, v in st_now.items() if k in keys_keep and v is not None}
            historial.setdefault("ig_identities", {})[cuenta_id] = {
                "sid_prefix": sid_val[:16],
                "settings": st_clean,
            }
            guardar_historial(historial)
        except Exception:
            pass

    def _hidratar_sesion_silenciosa(sid_val):
        """
        Restaura la sesión en memoria como la app Android nativa cuando la cookie ya fue validada,
        evitando llamar a users/{id}/info/ en cada subida (0 llamadas extra a endpoints de perfil).
        """
        m_uid = re.match(r"^(\d+)", sid_val or "")
        if not m_uid:
            return False
        uid_str = m_uid.group(1)
        cl.settings["cookies"] = {"sessionid": sid_val, "ds_user_id": uid_str}
        cl.init()
        cl.authorization_data = {
            "ds_user_id": uid_str,
            "sessionid": sid_val,
            "should_use_header_over_cookies": True,
        }
        cl.username = cuenta_id
        cl.private.cookies.set("sessionid", sid_val)
        cl.private.cookies.set("ds_user_id", uid_str)
        cl.private.headers.update(cl.base_headers)
        cl.private.headers.update({"Authorization": cl.authorization})
        _limpiar_headers_instagrapi(cl.private.headers)
        return True

    conectado = False
    error_login = ""
    if sid:
        try:
            saved_prefix = (ig_saved.get("sid_prefix") or "") if isinstance(ig_saved, dict) else ""
            if identidad_restaurada and saved_prefix and sid.startswith(saved_prefix):
                print(f"  [{cuenta_id}] ⚡ Sesión activa restaurada en memoria sin re-login ({nombre_cuenta}).")
                conectado = _hidratar_sesion_silenciosa(sid)
            else:
                print(f"  [{cuenta_id}] Iniciando sesión en Instagram ({nombre_cuenta})...")
                cl.login_by_sessionid(sid)
                conectado = True
                _guardar_huella_completa(sid)
        except Exception as e:
            error_login = str(e)
            print(f"  [{cuenta_id}] Aviso: falló login_by_sessionid principal ({e}).")
            # Auto-respaldo: si en historial_bot.json hay una sesión distinta recién renovada, validar que sea del mismo UID antes de probarla
            sid_backup = urllib.parse.unquote(((historial or {}).get("ig_sessions") or {}).get(cuenta_id, "").strip())
            expected_uid = ((identities.get(cuenta_id) or {}).get("sid_prefix") or "").split(":")[0].strip()
            backup_uid = sid_backup.split(":")[0].strip() if sid_backup else ""
            if sid_backup and sid_backup != sid and (not expected_uid or not backup_uid or backup_uid == expected_uid):
                try:
                    print(f"  [{cuenta_id}] Probando sesión de respaldo guardada en historial_bot.json...")
                    cl.login_by_sessionid(sid_backup)
                    conectado = True
                    sid = sid_backup
                    _guardar_huella_completa(sid_backup)
                    print(f"  [{cuenta_id}] ✅ Sesión de respaldo conectada con éxito.")
                except Exception as e_bk:
                    error_login = str(e_bk)
                    print(f"  [{cuenta_id}] Aviso: también falló sesión de respaldo ({e_bk}).")
            elif sid_backup and expected_uid and backup_uid and backup_uid != expected_uid:
                print(f"  [{cuenta_id}] 🛡️ Sesión de respaldo ignorada por seguridad (UID {backup_uid} != esperado {expected_uid}).")

    if not conectado and user and pwd:
        try:
            cl.login(user, pwd)
            conectado = True
        except Exception as e:
            error_login = str(e)
            print(f"  [{cuenta_id}] ERROR iniciando sesión: {e}")

    if not conectado:
        alerta = (
            f"🚨 ALERTA DE SESIÓN CADUCADA EN {nombre_cuenta}\n\n"
            f"Instagram rechazó la sesión ({error_login[:140]}).\n\n"
            f"🛠️ Cómo renovarla al instante desde Telegram:\n"
            f"1) Envía /login o toca 🔐 Renovar Sesión en el menú del bot.\n"
            f"2) Ingresa tu usuario/contraseña o sessionid (si pide 2FA, responde con el código de 6 dígitos aquí mismo).\n\n"
            f"💡 Alternativa PC: ejecuta EXTRAER_SESION_IG.bat y actualiza `{secret_name}`.\n\n"
            f"⏸️ Pausé {nombre_cuenta} 24 h en el piloto automático (se reactiva sola o al renovar con /login)."
        )
        pausar_cuenta(historial, cuenta_id, 24)
        enviar_mensaje_telegram(chat_id_tg, alerta)
        return False

    print(f"  [{cuenta_id}] Subiendo Reel a Instagram: {os.path.basename(video_path)}...")
    print(f"  [{cuenta_id}] Descripción: {caption}")

    # Neutralizar firmas forenses de instagrapi ("media_folder": "ScreenRecorder", "poster_frame_index": 70)
    import random as _rnd_ig
    carpetas_reales = {
        "samsung": ["Camera", "DCIM", "Movies"],
        "xiaomi": ["Camera", "DCIM", "Movies"],
        "motorola": ["Camera", "Movies", "DCIM"],
        "google": ["Camera", "Movies", "DCIM"],
    }
    marca_dev = str((device_cfg or {}).get("manufacturer", "")).lower()
    folder_opciones = carpetas_reales.get(marca_dev, ["Camera", "DCIM", "Movies"])
    ts_export = time.gmtime(time.time() - _rnd_ig.randint(45, 240))
    extra_forense = {
        "media_folder": _rnd_ig.choice(folder_opciones),
        "poster_frame_index": _rnd_ig.randint(32, 115),
        "date_time_original": time.strftime("%Y%m%dT%H%M%S.000Z", ts_export),
    }

    kwargs = {"path": Path(video_path), "caption": caption, "extra_data": extra_forense}
    if cover_path and os.path.exists(cover_path):
        kwargs["thumbnail"] = Path(cover_path)
        print(f"  [{cuenta_id}] Portada personalizada adjunta: {os.path.basename(cover_path)}")

    # Apertura natural de la app antes de subir el Reel (pausa humana suave sin llamar a current_user repetitivo)
    time.sleep(_rnd_ig.uniform(4.0, 7.5))

    # Pre-renderizar en segundo plano el video teaser de 15s solo si auto_story está explícitamente activado
    auto_story = bool(cfg_cuenta.get("auto_story", False))
    future_teaser = _IA_BG_POOL.submit(generar_teaser_historia, video_path, 15.0) if auto_story else None

    # Subida segura: máximo 2 intentos (solo reintenta en fallos temporales de red/5xx, nunca en rechazo 4xx de Instagram)
    ultimo_err = ""
    for intento in range(1, 3):
        try:
            if intento > 1:
                print(f"  [{cuenta_id}] Reintentando subida a Instagram (intento {intento}/2)...")
            media = cl.clip_upload(**kwargs)
            _guardar_huella_completa(sid)
            pk = getattr(media, "pk", None) or getattr(media, "id", "OK")
            code = getattr(media, "code", "")
            link = f"https://www.instagram.com/reel/{code}/" if code else f"ID: {pk}"
            print(f"  [{cuenta_id}] SUBIDO CON ÉXITO A INSTAGRAM: {link}")

            # [Mejora Velocidad] Enviar el video a Telegram EN PARALELO mientras se publica el comentario y la Historia
            fut_tg_async = None
            if chat_id_tg:
                caption_subido_async = (
                    f"🎉 <b>¡Reel publicado en {nombre_cuenta}!</b>\n\n"
                    f"📌 <b>Hook:</b> {hook}\n"
                    f"🔗 <b>Enlace IG:</b> {link}\n\n"
                    f"📝 <b>Copy:</b>\n{caption}\n\n"
                    f"📥 <i>Aquí tienes tu copia en HD guardada en Telegram.</i>"
                )
                def _entregar_tg_bg():
                    ok_e = enviar_video_telegram(chat_id_tg, video_path, caption=caption_subido_async)
                    if not ok_e:
                        enviar_mensaje_telegram(
                            chat_id_tg,
                            f"🎉 <b>¡Reel publicado en {nombre_cuenta}!</b>\n\n"
                            f"📌 <b>Hook:</b> {hook}\n"
                            f"🔗 <b>Enlace IG:</b> {link}\n\n"
                            f"📝 <b>Copy:</b>\n{caption}\n\n"
                            f"ℹ️ <i>(Ya está publicado y 100% visible en tu Instagram).</i>"
                        )
                fut_tg_async = _IA_BG_POOL.submit(_entregar_tg_bg)

            # [Mejora 1, 2 y 4] Auto-Comentario Viral Dinámico + Fijar arriba (Pin Comment) con tiempos de escritura humanos
            comentario_cfg = (cfg_cuenta.get("auto_comment") or "").strip()
            if comentario_cfg and comentario_cfg.lower() not in ("no", "off", "none", "0", "false") and pk and pk != "OK":
                try:
                    time.sleep(_rnd_ig.uniform(6.5, 11.0))
                    comentario_auto = generar_comentario_viral(
                        parte_num=parte_num,
                        custom_comment=comentario_cfg,
                        tiene_partes=tiene_partes,
                        hook=hook,
                        raw_desc=raw_desc or caption,
                        cuenta_id=cuenta_id
                    )
                    comment_obj = cl.media_comment(str(pk), comentario_auto)
                    c_pk = getattr(comment_obj, "pk", None) or getattr(comment_obj, "id", None)
                    print(f"  [{cuenta_id}] 💬 Auto-comentario viral publicado: {comentario_auto}")

                    # Fijar el comentario arriba (Pin Comment) con pausa humana realista
                    if c_pk:
                        try:
                            time.sleep(_rnd_ig.uniform(3.0, 5.5))
                            try:
                                cl.comment_pin(str(pk), str(c_pk))
                            except TypeError:
                                cl.comment_pin(str(c_pk))
                            print(f"  [{cuenta_id}] 📌 Comentario fijado arriba exitosamente.")
                        except Exception as e_pin:
                            print(f"  [{cuenta_id}] Aviso fijando comentario: {e_pin}")
                except Exception as ec:
                    print(f"  [{cuenta_id}] Aviso publicando auto-comentario: {ec}")

            # [Mejora Viral] Auto-Compartir Reel en Historia: VIDEO real de 15 segundos con audio + Link Sticker
            if auto_story and pk and pk != "OK":
                try:
                    from instagrapi.types import StoryLink
                    print(f"  [{cuenta_id}] 📲 Preparando video teaser de 15 segundos con audio para la Historia...")
                    media_pk_int = int(cl.media_pk(str(pk)))

                    shortcode = code or ""
                    if not shortcode:
                        try:
                            shortcode = cl.media_code_from_pk(media_pk_int)
                        except Exception:
                            shortcode = ""
                    reel_url = f"https://www.instagram.com/reel/{shortcode}/" if shortcode else (link if str(link).startswith("http") else "https://www.instagram.com/")

                    # 1. Obtener el teaser de 15s ya pre-renderizado en paralelo mientras subía el Reel
                    teaser_vid = future_teaser.result(timeout=45) if future_teaser else generar_teaser_historia(video_path, dur_seg=15.0)
                    future_teaser = None
                    thumb_vid = (teaser_vid + ".thumb.jpg") if teaser_vid else None
                    story_res = None

                    if teaser_vid and os.path.exists(teaser_vid):
                        print(f"  [{cuenta_id}] 🎬 Subiendo video teaser de 15s a Historias con Link Sticker interactivo...")
                        try:
                            upload_kwargs = {
                                "caption": "👆 Toca para ver el Reel completo",
                                "links": [StoryLink(webUri=reel_url, x=0.5, y=0.85)],
                            }
                            if thumb_vid and os.path.exists(thumb_vid):
                                upload_kwargs["thumbnail"] = Path(thumb_vid)
                            elif cover_path and os.path.exists(cover_path):
                                upload_kwargs["thumbnail"] = Path(cover_path)

                            story_res = cl.video_upload_to_story(
                                Path(teaser_vid),
                                **upload_kwargs
                            )
                        except Exception as e_v_story:
                            print(f"  [{cuenta_id}] Aviso al subir video de historia ({e_v_story}), probando respaldo con foto...")
                            bg_hd = generar_fondo_historia_hd(video_path, cover_path)
                            bg_path = Path(bg_hd) if (bg_hd and os.path.exists(bg_hd)) else (Path(cover_path) if (cover_path and os.path.exists(cover_path)) else None)
                            if bg_path:
                                story_res = cl.photo_upload_to_story(
                                    bg_path,
                                    caption="👆 Toca para ver el Reel completo",
                                    links=[StoryLink(webUri=reel_url, x=0.5, y=0.85)]
                                )
                            if bg_hd and os.path.exists(bg_hd) and bg_hd != cover_path:
                                try:
                                    os.remove(bg_hd)
                                except Exception:
                                    pass
                        finally:
                            if teaser_vid and os.path.exists(teaser_vid):
                                try:
                                    os.remove(teaser_vid)
                                except Exception:
                                    pass
                            if thumb_vid and os.path.exists(thumb_vid):
                                try:
                                    os.remove(thumb_vid)
                                except Exception:
                                    pass
                    else:
                        print(f"  [{cuenta_id}] Aviso: no se pudo generar el video teaser de 15s.")

                    story_pk = getattr(story_res, "pk", None) or getattr(story_res, "id", "OK")
                    print(f"  [{cuenta_id}] ✅ Historia en video de 15s publicada con éxito (Story ID: {story_pk})")
                except Exception as e_story:
                    print(f"  [{cuenta_id}] Aviso al compartir en Historia: {e_story}")

            if fut_tg_async:
                try:
                    fut_tg_async.result(timeout=90)
                except Exception:
                    pass

            return link
        except Exception as e:
            ultimo_err = str(e)
            err_low = ultimo_err.lower()
            print(f"  [{cuenta_id}] Error en intento {intento}/2 al subir Reel: {ultimo_err}")

            # Si falló el proxy (407 / ProxyError / tunnel), NO pausar la cuenta IG 24h
            if any(k in err_low for k in ("proxyerror", "407", "tunnel connection failed", "cannot connect to proxy")):
                enviar_mensaje_telegram(
                    chat_id_tg,
                    f"🌐 <b>Error de proxy en {nombre_cuenta}</b> (tu cuenta IG NO fue pausada):\n<code>{ultimo_err[:180]}</code>"
                )
                return False

            # Si el error es de sesión caducada / challenge / login_required / 4xx de Instagram, no reintentar para evitar feedback_required
            if any(k in err_low for k in ("login_required", "challenge", "checkpoint", "not logged", "session", "logout", "feedback_required", "spam", "sentry", "two_factor", "consent_required", "action_blocked", "400", "403", "forbidden", "bad request")):
                alerta = (
                    f"🚨 ALERTA EN {nombre_cuenta} (`{secret_name}`)\n\n"
                    f"Instagram bloqueó o pidió verificación durante la subida:\n`{ultimo_err[:180]}`\n\n"
                    f"🛠️ Cómo resolverlo:\n"
                    f"1) Si es verificación/checkpoint, confirma 'Fui yo' en tu app de Instagram.\n"
                    f"2) Luego renueva la sesión con `RENOVAR_SESION_PROXY.bat` (100% vía proxy Verizon).\n\n"
                    f"⏸️ Pausé {nombre_cuenta} 24 h para proteger la cuenta (se reactiva sola al renovar sesión)."
                )
                pausar_cuenta(historial, cuenta_id, 24)
                enviar_mensaje_telegram(chat_id_tg, alerta)
                return False

            if intento < 2:
                print(f"  [{cuenta_id}] Error temporal de red; esperando 25 segundos para 1 único reintento seguro...")
                time.sleep(25)

    enviar_mensaje_telegram(
        chat_id_tg,
        f"⚠️ [{nombre_cuenta}] Fallaron los 2 intentos de subida a Instagram por error de red/servidor:\n`{ultimo_err[:180]}`"
    )
    return False


# ============================================================
#   FLUJO PRINCIPAL
# ============================================================

def main():
    modo_solo_render = "--no-upload" in sys.argv
    forzar_ultimo = "--force-latest" in sys.argv
    sincronizar_actuales = "--sync-only" in sys.argv
    modo_previa = "--previa" in sys.argv or os.environ.get("ACTION_MODE", "").strip().lower() == "preview"
    auto_diario = "--auto-diario" in sys.argv
    if "--reporte" in sys.argv:
        import reporte_diario
        return reporte_diario.main()
    url_manual = os.environ.get("MANUAL_URL", "").strip()
    hook_manual = os.environ.get("MANUAL_HOOK", "").strip()
    modo_marca = os.environ.get("WATERMARK_POS", "auto").strip() or "auto"
    cuenta_objetivo = os.environ.get("TARGET_ACCOUNT", "frutnovelas776").strip().lower() or "frutnovelas776"
    # Compatibilidad con alias antiguos
    if cuenta_objetivo == "cuenta1":
        cuenta_objetivo = "frutnovelas776"
    elif cuenta_objetivo == "cuenta2":
        cuenta_objetivo = "novelas_frutosass"

    cuenta_cli_explicita = False
    for i, arg in enumerate(sys.argv):
        if arg == "--url" and i + 1 < len(sys.argv):
            url_manual = sys.argv[i + 1].strip()
        elif arg == "--hook" and i + 1 < len(sys.argv):
            hook_manual = sys.argv[i + 1].strip()
        elif arg == "--marca" and i + 1 < len(sys.argv):
            modo_marca = sys.argv[i + 1].strip()
        elif arg == "--cuenta" and i + 1 < len(sys.argv):
            cuenta_objetivo = sys.argv[i + 1].strip().lower()
            cuenta_cli_explicita = True
        elif arg == "--chat-id" and i + 1 < len(sys.argv):
            try:
                chat_id_cli = int(sys.argv[i + 1].strip())
            except Exception:
                chat_id_cli = None
    if "chat_id_cli" not in locals():
        chat_id_cli = None
    try:
        _env_chat_raw = os.environ.get("CHAT_ID", "").strip()
        chat_id_env = int(_env_chat_raw) if _env_chat_raw else None
    except Exception:
        chat_id_env = None

    if auto_diario and not cuenta_cli_explicita and not url_manual:
        try:
            import planificador
            cid_plan, motivo_plan = planificador.elegir_cuenta(marcar_intento=True)
            print(f"  [Planificador Inteligente] {motivo_plan}")
            if not cid_plan:
                return 0
            cuenta_objetivo = cid_plan
        except Exception as e_plan:
            print(f"  Aviso consultando planificador: {e_plan}")

    print("=" * 65)
    print(f"  GRANJA TIKTOK -> AUTO_REEL -> INSTAGRAM ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})")
    print("=" * 65)

    preparar_cookies_tiktok_nube()
    granja = cargar_granja()
    historial = cargar_historial()
    procesados = set(str(x) for x in historial.get("processed_ids", []))
    series_counts = historial.get("series_counts", {})

    # Si lo llama el escuchador de Telegram (--chat-id), NO leer la bandeja de Telegram ni la cola
    # (el escuchador ya está leyendo Telegram en vivo; leerla aquí le robaría los mensajes)
    llamado_desde_escuchador = bool(chat_id_cli)

    # 1) Si no pasó link directo por botón, revisar si mandó link a su Bot de Telegram (Mejora 1)
    if not url_manual and not sincronizar_actuales and not llamado_desde_escuchador and not auto_diario:
        tg_url, tg_hook, tg_cuenta = revisar_bandeja_telegram(historial)
        if tg_url:
            url_manual = tg_url
            if tg_hook and not hook_manual:
                hook_manual = tg_hook
            if tg_cuenta:
                cuenta_objetivo = tg_cuenta
            print(f"  Link recibido desde Telegram para [{cuenta_objetivo.upper()}]: {url_manual}")
    elif url_manual == "__PENDING__":
        pend = historial.get("telegram_pending_video") or {}
        url_manual = (pend.get("url") or "").strip()
        if not hook_manual:
            hook_manual = (pend.get("hook") or "").strip()
        print(f"  Recuperando video pendiente de Telegram para [{cuenta_objetivo.upper()}]: {url_manual}")

    # 2) Si tampoco había mensaje nuevo en Telegram, revisar cola_videos.txt (Mejora 2)
    viene_de_cola = False
    raw_cola_url = ""
    if not url_manual and not sincronizar_actuales and not llamado_desde_escuchador:
        cola = leer_cola_videos()
        if auto_diario:
            cola = [c for c in cola if not re.match(r"^(todas|cuenta\d+)\s+https?://", c["url"], re.IGNORECASE)]
        if cola:
            raw_cola_url = cola[0]["url"]
            m_c = re.match(r"^(todas|cuenta\d+)\s+(https?://.+)$", raw_cola_url, re.IGNORECASE)
            if m_c:
                cuenta_objetivo = m_c.group(1).lower()
                url_manual = m_c.group(2).strip()
            else:
                url_manual = raw_cola_url
            if cola[0]["hook"] and not hook_manual:
                hook_manual = cola[0]["hook"]
            viene_de_cola = True
            print(f"  Tomando siguiente video de cola_videos.txt ({len(cola)} en cola) para [{cuenta_objetivo.upper()}]: {url_manual}")

    # 3) Determinar el video a procesar (usando la fuente de TikTok propia de la cuenta seleccionada)
    cfg_seleccionada = granja.get(cuenta_objetivo) or granja.get("cuenta1") or {}
    solo_telegram_y_cola = "--only-queue-or-tg" in sys.argv
    if url_manual:
        print(f"  Procesando video elegido para [{cuenta_objetivo.upper()}] -> {url_manual}")
        elegido = obtener_info_video_directo(url_manual)
        es_admin_manual = str(chat_id_cli or os.environ.get("CHAT_ID", "")).strip() == "8804356608"
        if not modo_previa and not modo_solo_render and not es_admin_manual and cuenta_objetivo not in ("todas", "all"):
            vid_chk = str(elegido.get("id") or "")
            for h_item in (historial.get("history") or []):
                if str(h_item.get("id") or "") == vid_chk and cuenta_objetivo in (h_item.get("accounts") or []) and h_item.get("ig_link"):
                    chat_dup = chat_id_cli or cfg_seleccionada.get("owner_chat_id") or historial.get("telegram_chat_id")
                    msg_dup = (
                        f"🛡️ <b>Escudo Anti-Duplicados:</b> Este video (ID <code>{vid_chk}</code>) ya fue publicado anteriormente en <b>@{cuenta_objetivo}</b>.\n\n"
                        f"🔗 <b>Publicación existente:</b>\n{h_item.get('ig_link')}\n\n"
                        f"💡 <i>Si deseas subirlo a otra cuenta distinta de tu granja, selecciónala en los botones.</i>"
                    )
                    print(f"  [Anti-Duplicados] Video {vid_chk} ya publicado en @{cuenta_objetivo}. Omitiendo doble subida.")
                    if chat_dup:
                        enviar_mensaje_telegram(chat_dup, msg_dup)
                    if viene_de_cola:
                        quitar_de_cola(raw_cola_url or url_manual)
                    return 0
        pendientes = [elegido]
    elif solo_telegram_y_cola or auto_diario:
        print("  [Piloto Automático] No hay videos pendientes en cola_videos.txt. Saliendo sin descargar videos al azar.")
        return 0
    else:
        videos = obtener_videos_recientes(
            max_videos=30 if sincronizar_actuales else 15,
            user_url=cfg_seleccionada.get("tiktok_source_url") or TIKTOK_USER_URL,
            channel_id=cfg_seleccionada.get("tiktok_channel_id") or "",
        )
        if not videos:
            print("  No se obtuvieron videos en esta revisión. Saliendo.")
            if llamado_desde_escuchador:
                enviar_mensaje_telegram(
                    chat_id_cli,
                    f"⚠️ [@{cuenta_objetivo}] No pude leer videos de {cfg_seleccionada.get('tiktok_source_url', '')}. Reintento en el próximo turno."
                )
            return 0

        if sincronizar_actuales:
            nuevos_sync = 0
            for v in videos:
                if v["id"] not in procesados:
                    historial.setdefault("processed_ids", []).append(v["id"])
                    procesados.add(v["id"])
                    nuevos_sync += 1
            guardar_historial(historial)
            print(f"  Sincronización completada: {nuevos_sync} videos marcados como vistos (Total: {len(procesados)}).")
            return 0

        if forzar_ultimo:
            pendientes = [videos[0]]
        else:
            pendientes = [v for v in videos if v["id"] not in procesados]
            # Varias fuentes de TikTok por cuenta: "tiktok_sources": [url1, url2, ...] (se prueban en orden)
            extras = [u.strip() for u in (cfg_seleccionada.get("tiktok_sources") or []) if u and u.strip()]
            fuente_actual = (cfg_seleccionada.get("tiktok_source_url") or "").strip()
            if not pendientes and auto_diario:
                for u_extra in extras:
                    if u_extra == fuente_actual:
                        continue
                    print(f"  Sin videos nuevos; probando otra fuente de la cuenta: {u_extra}")
                    videos_x = obtener_videos_recientes(max_videos=15, user_url=u_extra, channel_id="")
                    pendientes = [v for v in videos_x if v["id"] not in procesados]
                    if pendientes:
                        break

        if not pendientes:
            print("  No hay videos pendientes en cola ni nuevos en el perfil.")
            if auto_diario:
                enviar_mensaje_telegram(
                    cfg_seleccionada.get("owner_chat_id") or historial.get("telegram_chat_id"),
                    f"🚨 [@{cuenta_objetivo}] Le tocaba publicar pero NO quedan videos nuevos (+30s). "
                    f"Agrega links a cola_videos.txt o configura `tiktok_source_url` para esa cuenta."
                )
            if llamado_desde_escuchador:
                enviar_mensaje_telegram(
                    chat_id_cli,
                    f"ℹ️ [@{cuenta_objetivo}] Ya subí todos los videos recientes (+30s) de {cfg_seleccionada.get('tiktok_source_url', '')}. "
                    f"Espero a que ese canal publique nuevos."
                )
            return 0

        pendientes.sort(key=lambda x: (x.get("timestamp") or 0, x["id"]))
        elegido = pendientes[0]
        if auto_diario and len(pendientes) <= 3:
            enviar_mensaje_telegram(
                cfg_seleccionada.get("owner_chat_id") or historial.get("telegram_chat_id"),
                f"⚠️ Suministro bajo: después de este Reel quedan solo {len(pendientes) - 1} video(s) nuevo(s) para @{cuenta_objetivo}. "
                f"Agrega fuentes de TikTok o links a la cola."
            )

    vid_id = elegido["id"]
    url = elegido["url"]
    raw_desc = elegido["description"]

    info = analizar_descripcion_tiktok(
        raw_desc,
        series_counts,
        custom_hook=hook_manual,
        hashtags_cuenta=cfg_seleccionada.get("hashtags_default"),
        semilla=vid_id,
        cuenta_id=cuenta_objetivo,
    )
    print("-" * 65)
    print(f"  ID TikTok  : {vid_id}")
    print(f"  URL        : {url}")
    print(f"  Desc orig. : {raw_desc}")
    print(f"  Hook Video : {info['hook']}")
    print(f"  Caption IG : {info['caption_ig']}")
    print(f"  Modo Marca : {modo_marca}")
    print("-" * 65)

    os.makedirs(AUTO_REEL.REFS, exist_ok=True)
    os.makedirs(AUTO_REEL.OUT_DIR, exist_ok=True)
    try:
        _limite_out = time.time() - 7 * 86400
        for _fn_old in os.listdir(AUTO_REEL.OUT_DIR):
            _p_old = os.path.join(AUTO_REEL.OUT_DIR, _fn_old)
            if os.path.isfile(_p_old) and os.path.getmtime(_p_old) < _limite_out:
                os.remove(_p_old)
    except Exception:
        pass

    chat_id_tg = chat_id_cli or chat_id_env or cfg_seleccionada.get("owner_chat_id") or historial.get("telegram_chat_id")

    # [Mejora 3] Pre-Flight Check: Verificar credenciales y escudos anti-ban ANTES de descargar/renderizar
    solo_entrega_global_pre = False
    try:
        if os.path.exists(GRANJA_PATH):
            with open(GRANJA_PATH, "r", encoding="utf-8") as _fg_pre:
                solo_entrega_global_pre = bool((json.load(_fg_pre) or {}).get("solo_entrega_telegram", False))
    except Exception:
        pass

    cuentas_a_verificar = [cuenta_objetivo] if cuenta_objetivo not in ("todas", "all") else [k for k, v in granja.items() if v.get("activa", False)]
    for cid_chk in cuentas_a_verificar[:1]:
        cfg_chk = granja.get(cid_chk) or {}
        es_solo_ent_chk = solo_entrega_global_pre or bool(cfg_chk.get("solo_entrega_telegram", False)) or os.environ.get("FORCE_SOLO_ENTREGA", "").strip().lower() == "true"
        if es_solo_ent_chk or modo_previa or modo_solo_render:
            continue
        sec_name = cfg_chk.get("secret_sessionid") or "IG_SESSIONID"
        sid_chk, u_chk, p_chk, _ = obtener_credenciales_ig(sec_name, historial=historial, cuenta_id=cid_chk)
        if not sid_chk and not (u_chk and p_chk):
            msg_err = f"🚨 [@{cid_chk}] Sesión de Instagram no disponible en `{sec_name}`. Abortando para no gastar minutos."
            print(f"  {msg_err}")
            if chat_id_tg:
                enviar_mensaje_telegram(chat_id_tg, msg_err)
            return 1
        if len(cuentas_a_verificar) == 1:
            ok_shield, msg_shield = verificar_escudos_antiban(cid_chk, cfg_chk, historial, granja, chat_id_tg=chat_id_tg)
            if not ok_shield:
                print(f"  [Pre-Flight Anti-Ban] Frenado antes de descargar/renderizar para @{cid_chk}.")
                if chat_id_tg:
                    enviar_mensaje_telegram(chat_id_tg, msg_shield)
                return 0

    # Paso A: Descargar con AUTO_REEL (usando vid_id para cachear links cortos y play_url directo sin doble llamada API)
    slug = AUTO_REEL.slug_from_url(url, vid_id=vid_id)
    src = AUTO_REEL.download(url, slug, direct_play_url=elegido.get("play_url"))
    if not src:
        if viene_de_cola:
            quitar_de_cola(raw_cola_url or url_manual)
            msg_e = f"❌ No se pudo descargar el video de la cola ({url}). Lo retiré automáticamente de `cola_videos.txt` para no bloquear los siguientes videos."
        else:
            msg_e = f"❌ No se pudo descargar el video de TikTok ({url}). Verifica que el link sea válido."
        print(f"  {msg_e}")
        enviar_mensaje_telegram(chat_id_tg, msg_e)
        return 1

    # Paso B: Medir duración y metadatos del video fuente (Quality Gate)
    v_meta = AUTO_REEL.get_video_meta(src) if hasattr(AUTO_REEL, "get_video_meta") else {}
    dur = (v_meta.get("duration") if v_meta else None) or AUTO_REEL.get_duration(src)
    if not dur:
        if viene_de_cola:
            quitar_de_cola(raw_cola_url or url_manual)
        msg_e = "❌ No se pudo medir la duración del video con FFmpeg."
        print(f"  {msg_e}")
        enviar_mensaje_telegram(chat_id_tg, msg_e)
        return 1
    print(f"  Duración medida: {dur:.1f} s | Vertical: {v_meta.get('is_vertical', True)} | Audio: {v_meta.get('has_audio', True)}")

    # Detección de duplicados por contenido (solo en piloto automático; en manual o vista previa ahorramos 3 procesos FFmpeg)
    huellas = huella_video(src, dur) if auto_diario else []
    dup = buscar_duplicado(historial, huellas) if huellas else None
    if dup:
        aviso_dup = f"♻️ Este video es casi idéntico a uno ya publicado (ID {dup.get('id')}). "
        if auto_diario:
            if vid_id not in procesados:
                historial.setdefault("processed_ids", []).insert(0, vid_id)
            guardar_historial(historial)
            if viene_de_cola:
                quitar_de_cola(raw_cola_url or url_manual)
            enviar_mensaje_telegram(chat_id_tg, aviso_dup + "Lo salté y probaré con otro en el próximo turno.")
            print("  Duplicado por contenido: omitido.")
            return 0
        enviar_mensaje_telegram(chat_id_tg, aviso_dup + "Como lo pediste tú, continúo igualmente.")
    msg_render_id = enviar_mensaje_telegram(
        chat_id_tg,
        f"📥 Video descargado ({dur:.0f}s) | Hook: {info['hook']}\n🎬 Renderizando 1080x1920 con FFmpeg en la nube..."
    )

    # Determinar qué cuentas de la granja van a recibir este video (filtrando por dueño si viene de Telegram)
    cuenta_fallback = next((k for k, v in granja.items() if v.get("activa", False)), next(iter(granja.keys()), "frutnovelas776"))
    if cuenta_objetivo in ("todas", "all"):
        if chat_id_cli:
            cuentas_a_subir = [
                k for k, v in granja.items()
                if v.get("activa", False) and int(v.get("owner_chat_id") or 8804356608) == int(chat_id_cli)
            ]
        else:
            cuentas_a_subir = [k for k, v in granja.items() if v.get("activa", False)]
        if not cuentas_a_subir:
            cuentas_a_subir = [cuenta_fallback]
    else:
        if cuenta_objetivo in granja:
            cuentas_a_subir = [cuenta_objetivo]
        else:
            match_alias = next(
                (k for k, v in granja.items() if (v.get("nombre") or "").strip().lstrip("@").lower() == cuenta_objetivo.lstrip("@")),
                None
            )
            cuentas_a_subir = [match_alias or cuenta_fallback]

    links_publicados = []
    archivos_temporales = [src]

    for idx_c, cid in enumerate(cuentas_a_subir):
        cfg_c = granja.get(cid) or {}
        estilo = cfg_c.get("estilo_unico") or {}
        cta_raw = (cfg_c.get("cta") or AUTO_REEL.CTA).strip()
        if not cta_raw or cta_raw == "SÍGUEME PARA DESCUBRIR|LA PRÓXIMA HISTORIA":
            cta_cuenta = random.choice([
                "SÍGUEME PARA DESCUBRIR|LA PRÓXIMA HISTORIA",
                "SÍGUEME SI QUIERES VER|LA SEGUNDA PARTE",
                "NO TE PIERDAS EL FINAL|SÍGUEME PARA MÁS",
                "GUARDA Y SÍGUEME PARA|MÁS HISTORIAS ASÍ",
                "SÍGUEME PARA SABER|QUÉ PASÓ DESPUÉS",
            ])
        else:
            cta_cuenta = cta_raw

        # Obtenemos el estilo rotativo dinámico para este post de esta cuenta (anti-repetición)
        estilo_post = obtener_siguiente_estilo(cid, historial)

        # Rotación especial de los 3 estilos para @cuenta_general
        if cid == "cuenta_general" or estilo.get("modo_hook") == "rotativo_3":
            rot_3 = [
                {
                    "name": "Dorado Viral",
                    "modo_hook": "drama",
                    "font_file": "impact.ttf",
                    "cta_color": "#FFE600",
                    "theme": {"name": "Gold", "fill": (15, 15, 20, 215), "outline": (255, 215, 0, 255), "accent": (255, 230, 40, 255)}
                },
                {
                    "name": "Cyan Neón Pro",
                    "modo_hook": "cyan_highlight",
                    "font_file": "trebucbd.ttf",
                    "cta_color": "#00F0FF",
                    "theme": {"name": "Cyan", "fill": (10, 20, 35, 215), "outline": (0, 235, 255, 255), "accent": (0, 240, 255, 255)}
                },
                {
                    "name": "Blanco Puro 3D",
                    "modo_hook": "blanco_puro",
                    "font_file": "impact.ttf",
                    "cta_color": "#FFFFFF",
                    "theme": {"name": "Blanco 3D", "fill": (15, 15, 15, 220), "outline": (255, 255, 255, 255), "accent": (255, 255, 255, 255)}
                }
            ]
            rot_idx = int((historial.get("account_style_rot") or {}).get(cid, 0)) % 3
            est_elegido = rot_3[rot_idx]
            estilo = {**estilo, **est_elegido}
            estilo_post = {
                **estilo_post,
                "name": est_elegido["name"],
                "font": est_elegido["font_file"],
                "accent_hex": est_elegido["cta_color"],
                "fill": est_elegido["theme"]["fill"],
                "outline": est_elegido["theme"]["outline"],
                "accent": est_elegido["theme"]["accent"]
            }
            if "account_style_rot" not in historial or not isinstance(historial["account_style_rot"], dict):
                historial["account_style_rot"] = {}
            historial["account_style_rot"][cid] = rot_idx + 1
            print(f"  🎨 [@cuenta_general] Estilo rotativo #{rot_idx + 1}/3 activado: {est_elegido['name']}")
        print(f"\n  >>> Procesando copia única para [{cid.upper()}] ({cfg_c.get('nombre', cid)}) | Estilo: {estilo_post['name']} ({estilo_post['font']}, {estilo_post['accent_hex']})...")
        nombre = f"REEL_{cid}_{info['serie_archivo']}" + ("" if info["parte"] in (0, 1) else f" parte {info['parte']}")
        out_path = os.path.join(AUTO_REEL.OUT_DIR, nombre + ".mp4")
        archivos_temporales.append(out_path)

        ok = AUTO_REEL.render(
            src, dur, info["hook"], cta_cuenta, out_path,
            zoom_w=estilo.get("zoom_w", 1090),
            zoom_h=estilo.get("zoom_h", 1939),
            cta_color=estilo.get("cta_color") or estilo_post["accent_hex"],
            font_file=estilo.get("font_file") or estilo_post["font"],
            speed_factor=estilo.get("speed_factor", 1.0),
            trim_start=estilo.get("trim_start", 0.0),
            is_vertical=v_meta.get("is_vertical", True),
            has_audio=v_meta.get("has_audio", True),
            modo_hook=estilo.get("modo_hook", "drama"),
            cuenta_id=cid,
        )
        if not ok:
            print(f"  [{cid}] ERROR durante el renderizado con FFmpeg.")
            continue

        badge_cuenta = cfg_c.get("nombre") or cid
        if aplicar_placa_marca(out_path, modo_marca=modo_marca, badge_text=badge_cuenta):
            AUTO_REEL.limpiar_metadatos(out_path)
        # Portada con la identidad visual rotativa coordinada con el video
        cover_jpg = generar_portada_reel(
            out_path, info["hook"], dur,
            estilo_idx=idx_c, raw_video_path=src,
            cfg_cuenta=cfg_c, cuenta_id=cid,
            estilo_rotativo=estilo_post
        )
        archivos_temporales.extend([cover_jpg, out_path + ".jpg"])

        if modo_previa:
            print(f"  🎬 MODO PREVIA: Enviando video terminado a Telegram ({chat_id_tg})...")
            caption_previa = (
                f"╔════════════════════════════════╗\n"
                f"   🎬 VISTA PREVIA LISTA PARA REVISAR\n"
                f"╚════════════════════════════════╝\n"
                f"📌 <b>Hook Personalizado:</b> {info['hook']}\n"
                f"⏱️ <b>Duración:</b> {dur:.1f}s | <b>Formato:</b> 1080x1920 HD\n"
                f"🎯 <b>Portada:</b> Frame Hunter seleccionada\n"
                f"🔗 <b>Fuente:</b> {url}\n\n"
                f"👇 <b>¿Te gusta el resultado? Elige la cuenta para publicarlo:</b>"
            )
            emojis_btn = ["🍓", "🍍", "🍉", "🍇", "🍊", "🍒", "🥝", "🍑", "🥭", "🍏"]
            cuentas_disp = [
                (k_c, v_c) for k_c, v_c in granja.items()
                if v_c.get("activa", False) and (not chat_id_tg or str(v_c.get("owner_chat_id", "")) == str(chat_id_tg))
            ]
            if not cuentas_disp:
                cuentas_disp = [(k_c, v_c) for k_c, v_c in granja.items() if v_c.get("activa", False)]
            if not cuentas_disp:
                cuentas_disp = list(granja.items())[:4]

            botones_aprobacion = []
            fila_actual = []
            for idx_b, (k_c, v_c) in enumerate(cuentas_disp):
                em = emojis_btn[idx_b % len(emojis_btn)]
                nom_b = v_c.get("nombre") or f"@{k_c}"
                fila_actual.append({"text": f"{em} {nom_b}", "callback_data": f"subir:{k_c}"})
                if len(fila_actual) == 2:
                    botones_aprobacion.append(fila_actual)
                    fila_actual = []
            if fila_actual:
                botones_aprobacion.append(fila_actual)
            botones_aprobacion.append([{"text": "🗑️ Descartar Video", "callback_data": "cancelar"}])
            ok_tg = enviar_video_telegram(
                chat_id_tg,
                out_path,
                caption=caption_previa,
                botones=botones_aprobacion
            )
            borrar_mensaje_telegram(chat_id_tg, msg_render_id)
            if ok_tg:
                print("  ✅ Video de vista previa enviado a Telegram con éxito.")
            else:
                print("  ⚠️ Falló el envío del video a Telegram.")
            return 0

        # Modo Solo Entrega a Telegram (0% contacto con Instagram: entrega video HD + título + descripción + hashtags)
        solo_entrega_global = False
        try:
            if os.path.exists(GRANJA_PATH):
                with open(GRANJA_PATH, "r", encoding="utf-8") as _fg_se:
                    solo_entrega_global = bool((json.load(_fg_se) or {}).get("solo_entrega_telegram", False))
        except Exception:
            pass
        forzar_entrega_env = os.environ.get("FORCE_SOLO_ENTREGA", "").strip().lower() == "true"
        es_solo_entrega = forzar_entrega_env or solo_entrega_global or bool(cfg_c.get("solo_entrega_telegram", False))

        if es_solo_entrega:
            if info.get("caption_future"):
                try:
                    res_cap = info["caption_future"].result(timeout=15)
                    if res_cap:
                        info["caption_ig"] = res_cap
                except Exception:
                    pass
                info["caption_future"] = None

            import html as _html_tg
            hook_clean = str(info.get("hook") or "").replace("|", " ").strip()
            copy_full = str(info.get("caption_ig") or "").strip()

            if hook_clean and not copy_full.lower().startswith(hook_clean.lower()):
                texto_plano = f"{hook_clean}\n\n{copy_full}".strip()
            else:
                texto_plano = copy_full or hook_clean
            # Envolver en <code> para copiar todo en 1 toque sin hashtags azules ni encabezados extra
            caption_entrega = f"<code>{_html_tg.escape(texto_plano)}</code>"
            print(f"  📦 MODO SOLO ENTREGA: Enviando video HD + título + descripción + hashtags a Telegram ({chat_id_tg})...")
            ok_tg = enviar_video_telegram(
                chat_id_tg, out_path, caption=caption_entrega,
                meta={
                    "hook": info.get("hook", ""),
                    "caption": copy_full,
                    "video_url": url,
                    "account": cid
                }
            )
            if cover_jpg and os.path.exists(cover_jpg):
                enviar_foto_telegram(chat_id_tg, cover_jpg, caption="🖼️ <b>Portada lista para Instagram Reels</b>")
            borrar_mensaje_telegram(chat_id_tg, msg_render_id)
            f_path_tg = ok_tg if isinstance(ok_tg, str) else ""
            delivery_data = {
                "status": "ready",
                "id": vid_id,
                "video_url": url,
                "file_path": f_path_tg,
                "hook": info.get("hook", ""),
                "caption": copy_full,
                "account": cid,
                "ts": int(time.time()),
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            try:
                with open("latest_delivery.json", "w", encoding="utf-8") as f_deliv:
                    json.dump(delivery_data, f_deliv, indent=2)
                historial["latest_delivery"] = delivery_data
                print("  💾 latest_delivery.json guardado para entrega web global.")
            except Exception as e_deliv:
                print(f"  Aviso guardando latest_delivery.json: {e_deliv}")

            if ok_tg:
                print("  ✅ Video y copy entregados en Telegram (0% contacto con Instagram).")
                links_publicados.append(f"• {cfg_c.get('nombre', cid)}: SOLO_ENTREGA_TELEGRAM")
            else:
                print("  ⚠️ Aviso: no se pudo enviar el video a Telegram, enviando texto de respaldo (no se marca como entregado).")
                enviar_mensaje_telegram(chat_id_tg, caption_entrega)
            continue

        if not modo_solo_render:
            if idx_c > 0:
                print("  Pausa de seguridad entre cuentas de la granja (12 s)...")
                time.sleep(12)

            last_uploads = historial.setdefault("last_upload_by_account", {})
            ok_shield, msg_shield = verificar_escudos_antiban(cid, cfg_c, historial, granja, chat_id_tg=chat_id_tg)
            if not ok_shield:
                print(f"  [Escudo Anti-Ban] Subida frenada para @{cid}.")
                borrar_mensaje_telegram(chat_id_tg, msg_render_id)
                if chat_id_tg:
                    enviar_mensaje_telegram(chat_id_tg, msg_shield)
                continue

            if info.get("caption_future"):
                try:
                    res_cap = info["caption_future"].result(timeout=10)
                    if res_cap:
                        info["caption_ig"] = res_cap
                except Exception:
                    pass
                info["caption_future"] = None

            ig_link = subir_reel_instagram(
                out_path, info["caption_ig"], cover_path=cover_jpg,
                historial=historial, cuenta_id=cid, cfg_cuenta=cfg_c,
                chat_id_override=chat_id_tg,
                parte_num=info.get("parte", 1),
                tiene_partes=info.get("tiene_partes", False),
                hook=info.get("hook", ""),
                raw_desc=raw_desc,
            )
            if ig_link:
                now_ts = time.time()
                last_uploads[cid] = now_ts
                historial["last_global_upload_ts"] = now_ts
                historial["last_global_upload_cid"] = cid
                (historial.get("pausa_cuentas") or {}).pop(cid, None)
                first_seen = historial.setdefault("account_first_seen", {})
                if cid not in first_seen:
                    first_seen[cid] = time.time()
                links_publicados.append(f"• {cfg_c.get('nombre', cid)}: {ig_link}")
            else:
                if chat_id_tg:
                    caption_fallo = (
                        f"⚠️ <b>No se pudo subir automáticamente a {cfg_c.get('nombre', cid)}</b>\n\n"
                        f"📌 <b>Hook:</b> {info['hook']}\n"
                        f"📝 <b>Copy:</b>\n{info['caption_ig']}\n\n"
                        f"📲 <b>¡Usa el Plan B en 5 segundos!</b>\n"
                        f"1) Toca este video y dale a <b>Compartir ➡️ Instagram</b>.\n"
                        f"2) Pega el texto de arriba y pulsa Publicar."
                    )
                    enviar_video_telegram(chat_id_tg, out_path, caption=caption_fallo)
        else:
            links_publicados.append(f"• {cfg_c.get('nombre', cid)}: SOLO_RENDER ({out_path})")

    borrar_mensaje_telegram(chat_id_tg, msg_render_id)

    if not links_publicados:
        return 1

    if viene_de_cola:
        quitar_de_cola(raw_cola_url or url_manual)

    resumen_links = "\n".join(links_publicados)
    # Solo enviar resumen global si se publicó en lote a más de 1 cuenta (evita duplicar la notificación individual)
    if chat_id_tg and not modo_solo_render and len(links_publicados) > 1:
        enviar_mensaje_telegram(
            chat_id_tg,
            f"✅ ¡Reel publicado en la Granja ({len(links_publicados)} cuentas)!\n\n📌 Hook: {info['hook']}\n📝 Copy: {info['caption_ig']}\n\n🔗 Publicaciones:\n{resumen_links}"
        )

    if vid_id not in procesados:
        historial.setdefault("processed_ids", []).insert(0, vid_id)
    historial["processed_ids"] = historial.get("processed_ids", [])[:500]
    if huellas:
        # Mejora #7: Guardado persistente de huellas enriquecidas con timestamp
        historial.setdefault("huellas_videos", []).insert(0, {
            "id": vid_id,
            "h": huellas,
            "ts": int(time.time()),
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        historial["huellas_videos"] = historial["huellas_videos"][:500]
    series_counts[info["serie_key"]] = info["parte"]
    historial["series_counts"] = series_counts
    historial.setdefault("history", []).insert(0, {
        "id": vid_id,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "title": raw_desc,
        "hook": info["hook"],
        "caption_ig": info["caption_ig"],
        "accounts": cuentas_a_subir,
        "ig_link": " | ".join(links_publicados),
    })
    historial["history"] = historial["history"][:200]
    guardar_historial(historial)

    if os.environ.get("GITHUB_ACTIONS") == "true":
        for f_tmp in archivos_temporales:
            if f_tmp and os.path.exists(f_tmp):
                try:
                    os.remove(f_tmp)
                except Exception:
                    pass

    print("=" * 65)
    print("  PROCESO COMPLETADO CON ÉXITO")
    print("=" * 65)
    return 0


if __name__ == "__main__":
    sys.exit(main())
