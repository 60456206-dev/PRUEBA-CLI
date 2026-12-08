# TikTok Radar · Guía de Despliegue 100% Autónomo en AWS

Cómo poner a funcionar TikTok Radar en tu servidor AWS para que **genere vídeos de forma independiente sin depender de este chat ni de tu computadora**.

---

## 1. Clonar el Repositorio en tu Servidor AWS

1. Conéctate a tu servidor AWS por SSH:
   ```bash
   ssh -i "tu-llave.pem" ubuntu@IP_DE_AWS
   ```
2. Clona este repositorio:
   ```bash
   git clone https://github.com/60456206-dev/TIKTOK-NEWS.git ~/TIKTOK-NEWS
   cd ~/TIKTOK-NEWS
   ```
   *(Si el repositorio es privado, introduce tu usuario de GitHub y como contraseña tu **Personal Access Token (PAT)** de GitHub, o agrega una clave SSH Deploy Key).*

---

## 2. Instalar el Entorno con 1 Solo Comando

Dentro de la carpeta del proyecto en tu servidor, ejecuta nuestro script de instalación:
```bash
bash tools/instalar_servidor_aws.sh
```
Este script instala automáticamente:
* Python 3, pip, Edge-TTS, Playwright y FFmpeg.
* Google Chrome Oficial (estable).
* Escritorio ligero XFCE y xRDP para que puedas iniciar sesión visualmente.
* El lanzador de Chrome con el puerto de depuración `9222` activado.

---

Para la serie de Karlo, configura el bot según su [guía de vinculación](WHATSAPP_BOT_SUPERVISOR.md). Instala también el motor de animación desde la raíz del proyecto.

```bash
npm ci --prefix motion_engine
```

## 3. Inicio de sesión para los planos que usan Google Flow

1. En tu computadora personal, abre la terminal y haz el túnel seguro:
   ```bash
   ssh -i "tu-llave.pem" -L 3389:localhost:3389 ubuntu@IP_DE_AWS
   ```
2. Abre tu aplicación de **Escritorio Remoto (RDP)** en tu PC y conéctate a:
   ```text
   localhost:3389
   ```
3. En el escritorio de Ubuntu, abre la terminal y ejecuta:
   ```bash
   ~/iniciar_flow_chrome.sh
   ```
4. Se abrirá Google Chrome en la página de Google Flow. Inicia sesión con tu cuenta de Google **una sola vez**. Cierra el escritorio remoto. La sesión quedará guardada en el disco de AWS para siempre.

---

## 4. Cómo Automatizarlo sin Abrir Este Chat

Para que el servidor trabaje solo en segundo plano, tienes dos opciones:

### Opción A: Programación Diaria por Cron (Recomendada)
Con el servidor en UTC, la paradoja comienza a las 16:30 de Perú y el episodio de ingeniería a las 19:00. El calendario incluye el reintento de adjuntos cada 15 minutos. Con `crontab -e` para el usuario `ubuntu`, integra las entradas de [crontab_2videos_peru.tab](tools/crontab_2videos_peru.tab) una sola vez, conservando los demás trabajos. Comprueba las entradas instaladas con `crontab -l`. Los turnos escriben en `~/produccion_radar.log`.

### Opción B: Ejecución Manual Rápida desde tu Celular o SSH
Cuando quieras un vídeo en cualquier momento sin entrar a este chat:
```bash
cd ~/TIKTOK-NEWS
python3 tools/ejecutar_todo.py --genre SLOT_1
```
El orquestador investiga, monta y revisa el episodio. Guarda el paquete en `~/TIKTOK-NEWS/entregas/` y, si supera los controles, lo envía al WhatsApp configurado. Para una revisión local se puede añadir `--no-whatsapp`.
