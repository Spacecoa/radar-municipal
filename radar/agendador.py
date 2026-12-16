"""Agendador de coleta diária do Radar Municipal.

Desenho deliberadamente simples: um script chamado por cron (ou Celery beat
na fase de produção), com estado em JSON — o que já rodou não roda de novo.

Uso:
    python -m radar.agendador              # coleta o que está devendo
    python -m radar.agendador --forcar     # recoleta hoje mesmo se já rodou

cron sugerido (diário às 6h):
    0 6 * * * cd /opt/radar-municipal && python -m radar.agendador
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

from radar.fontes import coletar
from radar.municipios_pr import listar

ESTADO_PATH = Path(os.getenv("RADAR_ESTADO", "/tmp/radar_estado.json"))


def carregar_estado(caminho: Path = ESTADO_PATH) -> dict:
    """Estado: {codigo_ibge: {"ultima_coleta": "AAAA-MM-DD", "falhas": [...]}}"""
    if caminho.exists():
        return json.loads(caminho.read_text(encoding="utf-8"))
    return {}


def salvar_estado(estado: dict, caminho: Path = ESTADO_PATH) -> None:
    caminho.write_text(json.dumps(estado, ensure_ascii=False, indent=2),
                       encoding="utf-8")


def pendentes(estado: dict, municipios: dict[str, str],
              hoje: date | None = None) -> list[str]:
    """Códigos IBGE cuja última coleta não é de hoje."""
    hoje = (hoje or date.today()).isoformat()
    return [c for c in municipios
            if estado.get(c, {}).get("ultima_coleta") != hoje]


def rodar(municipios: dict[str, str] | None = None, forcar: bool = False,
          coletar_fn=coletar, caminho: Path = ESTADO_PATH,
          hoje: date | None = None) -> dict:
    """Coleta diários de todos os municípios pendentes.

    Retorna resumo {codigo: {"status": ..., "n_diarios": ..., "falhas": ...}}.
    Falha de fonte NÃO interrompe os demais municípios.
    """
    municipios = municipios or listar()
    estado = carregar_estado(caminho)
    alvos = list(municipios) if forcar else pendentes(estado, municipios, hoje)
    resumo = {}
    for codigo in alvos:
        diarios, falhas = coletar_fn(codigo, dias=1)
        estado[codigo] = {
            "ultima_coleta": (hoje or date.today()).isoformat() if diarios else None,
            "n_diarios": len(diarios),
            "falhas_fontes": falhas,
        }
        resumo[codigo] = {"status": "ok" if diarios else "falha",
                          "n_diarios": len(diarios), "falhas": falhas}
        # TODO: diarios -> extrator_v2 -> anomalias -> alertas (pipeline completo)
    salvar_estado(estado, caminho)
    return resumo


if __name__ == "__main__":
    resultado = rodar(forcar="--forcar" in sys.argv)
    ok = sum(1 for r in resultado.values() if r["status"] == "ok")
    print(f"Coleta: {ok}/{len(resultado)} municípios ok")
    for codigo, r in resultado.items():
        if r["status"] != "ok":
            print(f"  FALHA {codigo}: {r['falhas']}")
