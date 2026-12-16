"""Extrator de contratações de diários oficiais.

Diários são texto semi-estruturado e cada município tem um formato. Estratégia:
1. Regex captura os padrões mais comuns (valor em R$, CNPJ, modalidade).
2. LLM open source (fase 2) refina os casos que o regex não cobre.

Cada contratação: {fornecedor, cnpj, valor, modalidade, objeto, data_diario}.
"""
import re

RE_VALOR = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2})", re.IGNORECASE)
RE_CNPJ = re.compile(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}")
RE_MODALIDADE = re.compile(
    r"(dispensa(?: de licitação)?|inexigibilidade|pregão(?: eletrônico| presencial)?"
    r"|tomada de preços|concorrência|adesão|carona)", re.IGNORECASE)


def _para_float(texto: str) -> float | None:
    """'1.234.567,89' -> 1234567.89"""
    try:
        return float(texto.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def extrair_contratacoes(texto_diario: str, data_diario: str = "") -> list[dict]:
    """Extrai contratações de um trecho de diário oficial.

    Heurística v1: cada bloco de ~800 caracteres contendo valor monetário +
    modalidade vira uma contratação candidata.
    """
    contratacoes = []
    for trecho in re.split(r"\n\s*\n", texto_diario):
        valores = RE_VALOR.findall(trecho)
        modal = RE_MODALIDADE.search(trecho)
        if not valores or not modal:
            continue
        valor = max((_para_float(v) for v in valores if _para_float(v)), default=None)
        if valor is None:
            continue
        cnpj = RE_CNPJ.search(trecho)
        contratacoes.append({
            "valor": valor,
            "modalidade": modal.group(0).lower(),
            "cnpj": cnpj.group(0) if cnpj else None,
            "objeto": " ".join(trecho.split())[:300],
            "data_diario": data_diario,
        })
    return contratacoes
