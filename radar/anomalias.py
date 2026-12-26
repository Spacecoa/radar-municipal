"""Regras de detecção de anomalias em contratações públicas.

ATENÇÃO: anomalia é uma PERGUNTA, não uma acusação. Os limites abaixo seguem a
Lei 14.133/2021 (licitações), art. 75. Vigentes em 2026 (Decreto 12.807/2025):
obras e serviços de engenharia até R$ 130.984,20; compras e outros serviços até
R$ 65.492,11. Valores reajustados anualmente por decreto — ATUALIZAR todo janeiro.
"""
from collections import defaultdict

# Limites de dispensa de licitação (Lei 14.133/21, art. 75 — atualizar anualmente)
# Vigente em 2026 (Decreto 12.807/2025): obras R$ 130.984,20 | compras/serviços R$ 65.492,11
LIMITE_DISPENSA_OBRAS = 130_984.20
LIMITE_DISPENSA_GERAL = 65_492.11


def fracionamento(contratacoes: list[dict], janela: float = 0.25) -> list[dict]:
    """Mesmo CNPJ, várias dispensas com valores logo abaixo do limite:
    padrão clássico de fatiamento para fugir da licitação."""
    por_cnpj = defaultdict(list)
    for c in contratacoes:
        if c.get("cnpj") and "dispensa" in (c.get("modalidade") or ""):
            por_cnpj[c["cnpj"]].append(c)
    alertas = []
    for cnpj, itens in por_cnpj.items():
        suspeitas = [i for i in itens
                     if LIMITE_DISPENSA_GERAL * (1 - janela) <= i["valor"] <= LIMITE_DISPENSA_OBRAS]
        if len(suspeitas) >= 2:
            alertas.append({
                "tipo": "fracionamento",
                "cnpj": cnpj,
                "n_contratacoes": len(suspeitas),
                "valor_total": round(sum(i["valor"] for i in suspeitas), 2),
                "pergunta": ("Por que este fornecedor recebeu várias dispensas com "
                             "valores próximos ao limite que exigiria licitação?"),
            })
    return alertas


def concentracao(contratacoes: list[dict], limiar: float = 0.5,
                 min_total: float = 100_000, min_amostra: int = 3) -> list[dict]:
    """Um único fornecedor com mais de `limiar` do valor total do período.

    Guardas anti-ruído: exige pelo menos `min_amostra` contratações E ao
    menos 2 fornecedores distintos — com 1 contratação ou 1 fornecedor,
    "100% do gasto" é trivial e geraria alerta espúrio.
    """
    if len(contratacoes) < min_amostra:
        return []
    por_cnpj = defaultdict(float)
    for c in contratacoes:
        if c.get("cnpj"):
            por_cnpj[c["cnpj"]] += c["valor"]
    if len(por_cnpj) < 2:
        return []
    # O denominador é o total do período, não só o valor com CNPJ: senão um
    # fornecedor pequeno parece concentrar quase tudo quando a maioria dos
    # atos não tem CNPJ extraído (caso real: 90 mil viravam "85%" de 8,6 mi).
    total = sum(c["valor"] for c in contratacoes)
    if total < min_total:
        return []
    return [
        {"tipo": "concentracao", "cnpj": cnpj,
         "valor_total": round(valor, 2), "participacao": round(valor / total, 2),
         "pergunta": (f"Este fornecedor concentra {valor / total:.0%} dos gastos "
                      "do período. Há concorrência real nas contratações?")}
        for cnpj, valor in por_cnpj.items() if valor / total > limiar
    ]


def pico_eleitoral(contratacoes: list[dict]) -> list[dict]:
    """Dispensas e inexigibilidades disparam em ano eleitoral (anos pares com
    eleição municipal). Regra simples: alerta estatístico por mês."""
    por_mes = defaultdict(float)
    for c in contratacoes:
        if c.get("data_diario") and "dispensa" in (c.get("modalidade") or ""):
            por_mes[c["data_diario"][:7]] += c["valor"]
    if len(por_mes) < 2:
        return []
    media = sum(por_mes.values()) / len(por_mes)
    return [
        {"tipo": "pico_dispensa", "mes": mes, "valor": round(valor, 2),
         "vezes_media": round(valor / media, 1),
         "pergunta": (f"O gasto por dispensa em {mes} foi {valor / media:.1f}x a "
                      "média. O que justifica o aumento?")}
        for mes, valor in por_mes.items() if media > 0 and valor > 2 * media
    ]


def detectar(contratacoes: list[dict]) -> list[dict]:
    return (fracionamento(contratacoes) + concentracao(contratacoes)
            + pico_eleitoral(contratacoes))
