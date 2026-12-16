"""Fontes de diários oficiais: cadeia de fallback plugável.

Ordem de tentativa por município:
1. Querido Diário (API nacional da OKBR) — cobertura ampla, texto já extraído
2. Agregador estadual do PR (Diário Oficial dos Municípios / associações)
3. Portal do próprio município (URL registrada manualmente)

Cada fonte implementa `buscar(codigo_ibge, dias) -> list[diario]` e
`baixar_texto(diario) -> str`. Diário: {data, url, municipio_ibge, fonte}.
Se todas falharem: o município entra na fila de falhas para revisão —
nunca inventar dados.
"""
from datetime import date, timedelta

import httpx

from radar import coletor


class FonteQueridoDiario:
    nome = "querido-diario"

    def buscar(self, codigo_ibge: str, dias: int) -> list[dict]:
        diarios = coletor.buscar_diarios(codigo_ibge, dias)
        return [{"data": d.get("date"), "url": d.get("url"),
                 "txt_url": d.get("txt_url"),
                 "municipio_ibge": codigo_ibge, "fonte": self.nome}
                for d in diarios]

    def baixar_texto(self, diario: dict) -> str:
        return coletor.baixar_texto(diario)


class FonteAgregadorPR:
    """Diário Oficial dos Municípios do Paraná (agregador das associações).

    NOTA: endpoint sujeito a validação em produção — a URL exata varia por
    associação (AMP, AMOP etc.). Registrar a URL que funcionar por município.
    """
    nome = "agregador-pr"
    URL_BASE = "https://www.diariooficialdosmunicipios.org"

    def buscar(self, codigo_ibge: str, dias: int) -> list[dict]:
        # TODO(produção): mapear codigo_ibge -> entidade no agregador e
        # listar edições recentes. Estrutura pronta, endpoint a validar.
        raise NotImplementedError("endpoint do agregador PR a validar em produção")

    def baixar_texto(self, diario: dict) -> str:
        r = httpx.get(diario["url"], timeout=120, follow_redirects=True)
        r.raise_for_status()
        return r.text


class FontePortalMunicipal:
    """Último recurso: página de diário do próprio município (URL manual)."""
    nome = "portal-municipal"

    def __init__(self, urls: dict[str, str] | None = None):
        self.urls = urls or {}  # {codigo_ibge: url_da_pagina_de_diarios}

    def buscar(self, codigo_ibge: str, dias: int) -> list[dict]:
        if codigo_ibge not in self.urls:
            raise NotImplementedError(f"sem URL registrada para {codigo_ibge}")
        # TODO(produção): parsear a página e listar edições recentes
        raise NotImplementedError("parser do portal a implementar por município")

    def baixar_texto(self, diario: dict) -> str:
        r = httpx.get(diario["url"], timeout=120, follow_redirects=True)
        r.raise_for_status()
        return r.text


def cadeia_padrao() -> list:
    return [FonteQueridoDiario(), FonteAgregadorPR(), FontePortalMunicipal()]


def coletar(codigo_ibge: str, dias: int = 1, fontes=None) -> tuple[list[dict], list[str]]:
    """Tenta as fontes em ordem. Retorna (diarios, falhas).

    falhas: nomes das fontes que falharam (para monitoramento).
    """
    fontes = fontes or cadeia_padrao()
    falhas = []
    for fonte in fontes:
        try:
            diarios = fonte.buscar(codigo_ibge, dias)
            if diarios:
                return diarios, falhas
            falhas.append(f"{fonte.nome}:vazio")
        except Exception as e:
            falhas.append(f"{fonte.nome}:{type(e).__name__}")
    return [], falhas
