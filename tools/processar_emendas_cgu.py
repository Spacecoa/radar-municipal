"""Filtra as emendas parlamentares federais dos municípios do piloto.

Fonte: arquivo único de dados abertos da CGU (Portal da Transparência),
EmendasParlamentares.csv — execução financeira de emendas (empenho,
liquidação, pagamento e restos a pagar). O recorte usa SOMENTE a coluna
"Código Município IBGE": sem chave territorial documentada, a linha não
entra — nunca se adivinha município pelo texto da localidade.

Uso:
    python tools/processar_emendas_cgu.py --csv /tmp/EmendasParlamentares.csv \
        --saida dados

Execução financeira não comprova entrega física do objeto. Valores são
registros oficiais de execução, não auditoria.
"""
import argparse
import csv
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

# Piloto: municípios com dados no painel. População: Censo 2022 (IBGE,
# agregado SIDRA 9514, variável 93, consultado em 26/12/2026).
MUNICIPIOS = {
    "4105805": {"nome": "Colombo", "populacao_censo2022": 232212},
    "4106902": {"nome": "Curitiba", "populacao_censo2022": 1773718},
    "4118204": {"nome": "Paranaguá", "populacao_censo2022": 145829},
    "4128104": {"nome": "Umuarama", "populacao_censo2022": 117095},
}

FONTE_URL = ("https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/"
             "saida/emendas-parlamentares/EmendasParlamentares.zip")
CONSULTA_URL = "https://www.portaltransparencia.gov.br/emendas/consulta"

METODO = (
    "Arquivo único oficial de dados abertos da CGU (Portal da Transparência), "
    "lido uma única vez e filtrado pela coluna Código Município IBGE. "
    "Entram somente linhas com a chave IBGE exata do município; localidades "
    "de texto livre sem código não são atribuídas. Valores são empenhado, "
    "liquidado, pago e restos a pagar conforme publicados, sem estimativa."
)
LIMITACOES = [
    "Execução financeira não comprova a entrega física do objeto da emenda.",
    "Dotação e autorizado não constam do arquivo CGU; aguardam integração SIOP.",
    "Emendas com localidade 'Sem informação' ou sem código IBGE não aparecem "
    "no recorte municipal — podem existir e beneficiar o município.",
    "O pagamento por habitante usa a população do Censo 2022 (IBGE) e serve "
    "apenas para comparação de escala entre municípios.",
]

# Colunas do arquivo oficial (separador ';', codificação latin-1).
C_CODIGO = "Código da Emenda"
C_ANO = "Ano da Emenda"
C_TIPO = "Tipo de Emenda"
C_AUTOR = "Nome do Autor da Emenda"
C_NUMERO = "Número da emenda"
C_IBGE = "Código Município IBGE"
C_FUNCAO = "Nome Função"
C_SUBFUNCAO = "Nome Subfunção"
C_EMP = "Valor Empenhado"
C_LIQ = "Valor Liquidado"
C_PAGO = "Valor Pago"
C_RP_PAGO = "Valor Restos A Pagar Pagos"


def _br_float(texto: str) -> float:
    """'1.234.567,89' -> 1234567.89; vazio/ilegível -> 0.0 (campo monetário
    oficial ausente conta como zero apenas na soma, nunca é inventado)."""
    t = (texto or "").strip()
    if not t:
        return 0.0
    try:
        return float(t.replace(".", "").replace(",", "."))
    except ValueError:
        return 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, required=True)
    ap.add_argument("--saida", type=Path, required=True)
    args = ap.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)

    bruto = args.csv.read_bytes()
    sha_csv = hashlib.sha256(bruto).hexdigest()
    por_ibge = {k: [] for k in MUNICIPIOS}
    linhas = 0
    with open(args.csv, encoding="latin-1", newline="") as f:
        for linha in csv.DictReader(f, delimiter=";", quoting=csv.QUOTE_ALL):
            linhas += 1
            ibge = (linha.get(C_IBGE) or "").strip()
            if ibge not in por_ibge:
                continue
            registro = {
                "codigo": linha[C_CODIGO].strip(),
                "ano": int(linha[C_ANO]),
                "tipo": linha[C_TIPO].strip(),
                "autor": linha[C_AUTOR].strip(),
                "numero": linha[C_NUMERO].strip(),
                "funcao": linha[C_FUNCAO].strip(),
                "subfuncao": linha[C_SUBFUNCAO].strip(),
                "empenhado": _br_float(linha[C_EMP]),
                "liquidado": _br_float(linha[C_LIQ]),
                "pago": _br_float(linha[C_PAGO]),
                "rp_pagos": _br_float(linha[C_RP_PAGO]),
                "consulta_url": CONSULTA_URL,
            }
            por_ibge[ibge].append(registro)

    print(f"{linhas} linhas no arquivo; sha256 {sha_csv[:12]}…")
    anos = set()
    for ibge, info in MUNICIPIOS.items():
        regs = por_ibge[ibge]
        regs.sort(key=lambda r: (r["ano"], r["codigo"]))
        anos.update(r["ano"] for r in regs)
        jsonl = args.saida / f"emendas-{ibge}.jsonl"
        jsonl.write_text("".join(
            json.dumps(r, ensure_ascii=False) + "\n" for r in regs), "utf-8")
        pago = sum(r["pago"] + r["rp_pagos"] for r in regs)
        print(f"{info['nome']}: {len(regs)} emendas, R$ {pago:,.2f} pagos "
              f"(incl. restos a pagar)", flush=True)

    cobertura = {
        "fonte": "cgu-portal-transparencia",
        "fonte_url": FONTE_URL,
        "consulta_url": CONSULTA_URL,
        "extraido_em": date.today().isoformat(),
        "sha256_csv": sha_csv,
        "linhas_no_arquivo": linhas,
        "anos": sorted(anos),
        "populacao_fonte": "Censo 2022 (IBGE, SIDRA 9514)",
        "municipios": {k: {"nome": v["nome"],
                           "populacao_censo2022": v["populacao_censo2022"],
                           "emendas": len(por_ibge[k])}
                       for k, v in MUNICIPIOS.items()},
        "metodo": METODO,
        "limitacoes": LIMITACOES,
    }
    (args.saida / "emendas-cobertura.json").write_text(
        json.dumps(cobertura, ensure_ascii=False, indent=1), "utf-8")
    print("FIM processamento emendas")


if __name__ == "__main__":
    main()
