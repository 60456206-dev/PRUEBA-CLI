# GUÍA DEL BOT DE WHATSAPP PROPIO Y MONITOREO EN AWS (`TIKTOK-NEWS`)

El bot entrega por WhatsApp el montaje final completo y cada versión final corregida tras la revisión. El MP4 se envía como archivo, con los hashtags en el mensaje y la portada como imagen. Los planos, las pruebas y los cortes intermedios se quedan en el proyecto.

Puedes consultar el avance con `!avance` o solicitar una producción desde el chat autorizado. El servicio funciona en AWS con systemd y recupera la conexión si se interrumpe.

## Entregas desde el Codespace

Cada equipo guarda su propia sesión. En la terminal privada del Codespace, desde la carpeta de TikTok Radar, ejecuta `bash whatsapp_bot/codespace.sh`. El comando arranca el bot en segundo plano o reutiliza el proceso local. En el teléfono de la cuenta del bot abre **WhatsApp → Dispositivos vinculados → Vincular un dispositivo** y escanea el QR. La terminal actualiza el código hasta que se vincule la cuenta. Puedes cerrar la vista con Ctrl+C. Repite el comando para retomar la sesión tras reiniciar el Codespace.

El bot comprueba la cuenta vinculada y el titular configurados en `~/.whatsapp_owner.json` mediante `botNumber` y `ownerWid`. La sesión y el QR quedan en `~/.wwebjs_auth/`. Conserva estos datos fuera de Git. El servicio usa `127.0.0.1:5050` dentro del Codespace. Deja el puerto sin reenviar.

Con `WA_DELIVERY_ONLY=1` el bot ignora pedidos entrantes, que gestiona AWS. Al conectarse y cada 15 minutos mientras esté activo revisa las carpetas con `WHATSAPP_PENDIENTE`. Usa `/send-delivery` para los finales revisados del titular y retira cada marca al comprobar los acuses del MP4 y de la portada. El registro local está en `~/.local/state/tiktok-radar/whatsapp-codespace/bot.log`.

---

## 1. Instalación y vinculación del bot

En tu servidor AWS (`~/TIKTOK-NEWS`), solo ejecuta:

```bash
cd ~/TIKTOK-NEWS
git pull origin main
bash whatsapp_bot/instalar_y_arrancar.sh
```

El script:
- Instala Node.js 20 LTS automáticamente si no lo tienes.
- Instala las dependencias (`whatsapp-web.js`, `express`).
- Configura el servicio permanente `tiktok-whatsapp-bot` en systemd.

## 2. Vincular WhatsApp al iniciar o después de un cierre de sesión

Desde una terminal privada del servidor, ejecuta el siguiente comando.
```bash
bash ~/TIKTOK-NEWS/whatsapp_bot/ver_qr.sh
```
Aparecerá el código QR en la consola. Abre WhatsApp en tu celular > **Dispositivos vinculados** > **Vincular un dispositivo** y escanea el QR.

El bot conserva la sesión en `~/.wwebjs_auth`. Si WhatsApp indica `LOGOUT`, hace falta volver a vincular el teléfono. El bot espera el nuevo QR y solo reinicia el navegador si no hay respuesta durante 45 segundos. Muestra el QR únicamente en la terminal privada. El bot retira el archivo al autenticar la sesión.

Cuando `http://127.0.0.1:5050/status` muestre `ready` en verdadero, puedes escribir al bot desde el chat autorizado.

* `!estado`: Te devuelve el uptime, uso de RAM, CPU y disco de AWS.
* `!generar`: Lanza la producción completa del Noticiero 3D en AWS (`tools/ejecutar_todo.py`).
* Cualquier pregunta en lenguaje natural (ej: *«¿Qué noticias se escanearon hoy?»* o *«¿Cuánto pesa el último vídeo?»*): El bot ejecuta a **Antigravity (`agy --dangerously-skip-permissions`)** en AWS y te responde al WhatsApp con su respuesta.

---

## 3. Fallback Tradicional (CallMeBot / Twilio)

Si en algún momento el bot local estuviera apagado, [`tools/whatsapp_monitor.py`](tools/whatsapp_monitor.py) cuenta con fallback automático hacia `~/.whatsapp_config.json` (CallMeBot o Twilio).


El script [`tools/whatsapp_monitor.py`](tools/whatsapp_monitor.py) tiene dos modos:

### Monitor opcional de entregas finales

El monitor registra el avance de los planos en el servidor. Para enviar el montaje completo comprueba que exista `WHATSAPP_PENDIENTE`, que la revisión del MP4 y la portada sea favorable y que falte el acuse de esa versión. Los antiguos archivos `WHATSAPP_AVISOS` ya no activan avisos por plano.

Para arrancarlo en segundo plano en el servidor:
```bash
cd ~/TIKTOK-NEWS
nohup python3 tools/whatsapp_monitor.py > ~/whatsapp_monitor.log 2>&1 &
```

---

### Modo B: Bot Interactivo Bidireccional con Antigravity (`agy`)

Si ejecutas el monitor con la bandera `--server`:
```bash
cd ~/TIKTOK-NEWS
nohup python3 tools/whatsapp_monitor.py --server --port 5055 > ~/whatsapp_monitor.log 2>&1 &
```

1. El webhook escucha en `127.0.0.1:5055`. Configura el número autorizado en `phone` de `~/.whatsapp_config.json` o en `WHATSAPP_PHONE`.
   - Para Twilio, configura un proxy HTTPS hacia el puerto local, `TWILIO_WEBHOOK_URL` con la URL pública exacta registrada en Twilio y `TWILIO_TOKEN` (o `twilio_token` en el archivo privado). El monitor valida la firma y el remitente. [Validación de solicitudes de Twilio](https://www.twilio.com/docs/usage/security#validating-requests-are-coming-from-twilio)
   - Para una pasarela propia, configura `WHATSAPP_WEBHOOK_TOKEN` y envía ese valor en la cabecera `Authorization: Bearer <token>` con el número del remitente en `phone`.
2. Cuando le envías un mensaje desde WhatsApp (por ejemplo: *«¿Qué plano se está generando ahora mismo?»*), el script ejecuta internamente en el servidor:
   ```bash
   agy --dangerously-skip-permissions -p "Eres el supervisor en AWS... Responde conciso para WhatsApp: <tu pregunta>"
   ```
3. `agy` lee el log, examina la carpeta de entregas y te devuelve la respuesta directamente a tu chat de WhatsApp.

---

## 4. Comandos de Control en el Servidor AWS

| Acción | Comando en el Servidor |
| :--- | :--- |
| **Ver log del monitor en vivo** | `tail -f ~/whatsapp_monitor.log` |
| **Detener el monitor de WhatsApp** | `pkill -f whatsapp_monitor.py` |
| **Comprobar si está corriendo** | `ps aux \| grep whatsapp_monitor.py` |
