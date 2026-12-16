"""Extrator fase 2: regex primeiro; blocos ambíguos vão para o LLM (Ollama).

Diários do Paraná (e do Brasil) não seguem padrão único: alguns municípios
usam tabelas, outros texto corrido. O regex cobre os casos limpos; o LLM
estrutura os blocos que têm CNPJ ou sinal de contratação mas escapam ao regex.

Regra de ouro (igual ao Leia por Mim): o LLM só estrutura o que está no texto —
JSON estrito, campos null quando ausentes, sem inventar.
LLM via colosso-core.
"""
import json
import re

import httpx

from colosso_core import llm as core_llm
from radar.extrator import extrair_contratacoes, RE_CNPJ, RE_MODALIDADE, RE_VALOR

PROMPT = """Você estrutura contratações públicas de diários oficiais municipais.
Do trecho abaixo, extraia APENAS JSON válido:
{"fornecedor": str|null, "cnpj": str|null, "valor": float|null,
 "modalidade": "dispensa"|"inexigibilidade"|"pregão"|"tomada de preços"|"concorrência"|"adesão"|"carona"|"outra"|null,
 "objeto": str|null (máx. 200 caracteres)}
Use null quando a informação não estiver no texto. Não invente.
Valor em reais como número (R$ 25.900,00 -> 25900.00).

TRECHO:
"""


def chamar_llm(trecho: str) -> str:
    return core_llm.chamar(PROMPT + trecho)


def _bloco_ambiguo(trecho: str) -> bool:
    """Tem sinal de contratação (CNPJ) mas o regex não pegou valor+modalidade."""
    return bool(RE_CNPJ.search(trecho)) and not (
        RE_VALOR.search(trecho) and RE_MODALIDADE.search(trecho))


def _via_llm(trecho: str, data_diario: str, llm) -> dict | None:
    try:
        dados = json.loads(llm(trecho))
    except (json.JSONDecodeError, httpx.HTTPError):
        return None
    if dados.get("valor") is None:
        return None
    return {
        "valor": float(dados["valor"]),
        "modalidade": (dados.get("modalidade") or "outra").lower(),
        "cnpj": dados.get("cnpj"),
        "fornecedor": dados.get("fornecedor"),
        "objeto": (dados.get("objeto") or "")[:300],
        "data_diario": data_diario,
        "fonte_extracao": "llm",
    }


def extrair_contratacoes_v2(texto_diario: str, data_diario: str = "",
                            llm=None) -> list[dict]:
    """Regex nos casos limpos + LLM nos blocos ambíguos.

    Sem `llm` (ou com Ollama fora do ar), degrada para o regex puro.
    """
    limpos = extrair_contratacoes(texto_diario, data_diario)
    for c in limpos:
        c["fonte_extracao"] = "regex"
    if llm is None:
        return limpos

    extras = []
    for trecho in re.split(r"\n\s*\n", texto_diario):
        if _bloco_ambiguo(trecho):
            achado = _via_llm(trecho, data_diario, llm)
            if achado:
                extras.append(achado)
    return limpos + extras
