"""Alertas cidadãos: transforma anomalias em texto simples para WhatsApp.

Envio via colosso_core.whatsapp (instância própria do radar).
"""
import os

from colosso_core.whatsapp import enviar_texto as _enviar

EVOLUTION_INSTANCE = os.getenv("EVOLUTION_INSTANCE", "radar-municipal")

CABECALHO = (
    "⚠️ Anomalia é uma PERGUNTA, não uma acusação. Estes dados são públicos "
    "(diário oficial). Você pode pedir explicação à prefeitura pela Lei de "
    "Acesso à Informação.\n\n"
)


def resumir(alertas: list[dict], municipio: str) -> str:
    """Resume os alertas em linguagem simples para envio no WhatsApp."""
    if not alertas:
        return f"✅ {municipio}: nenhuma anomalia detectada nos diários do período."
    linhas = [f"🔎 {municipio}: {len(alertas)} ponto(s) de atenção nos gastos:\n"]
    for a in alertas:
        valor = a.get("valor_total") or a.get("valor") or 0
        linhas.append(f"• {a['tipo'].upper()}: R$ {valor:,.2f} — {a['pergunta']}")
    return CABECALHO + "\n".join(linhas)


def enviar(numero: str, texto: str, cliente=None) -> dict:
    return _enviar(numero, texto, instancia=EVOLUTION_INSTANCE, cliente=cliente)
