"""Retoma los documentos de WhatsApp pendientes sin producir ni reenviar otros vídeos."""
from ejecutar_todo import acquire_production_lock, ProductionBusyError
from retencion_entregas import ROOT, rotate
from visual_originality import MASTER
from whatsapp_monitor import send_whatsapp_delivery


def main():
    try:
        with acquire_production_lock():
            sent = False
            for pending in sorted((ROOT / "entregas").glob("*/WHATSAPP_PENDIENTE")):
                if (pending.parent / MASTER).is_file() and send_whatsapp_delivery(
                    pending.parent, max_retries=1, send_text_fallback=False
                ):
                    pending.unlink(missing_ok=True)
                    sent = True
            if sent:
                rotate(ROOT,apply=True)
    except ProductionBusyError:
        return


if __name__ == "__main__":
    main()
