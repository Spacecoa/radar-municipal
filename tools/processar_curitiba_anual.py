"""Processa um recorte anual já baixado do Querido Diário para Curitiba.

Uso:
    python tools/processar_curitiba_anual.py \
        --cache /caminho/cache-qd/4106902 --saida /caminho/dados-piloto-confiavel

O cache contém textos/{sha1}.txt e textos/{sha1}.json. Nenhum dado é inventado
para completar falhas de download ou de cobertura.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar.extrator_curitiba import (extrair_contratacoes_curitiba,
                                      deduplicar_republicacoes)


def processar(cache: Path, saida: Path) -> dict:
    metadados = json.loads((cache / "metadados-1-ano.json").read_text("utf-8"))
    inicio = date.fromisoformat(metadados["inicio"])
    fim = date.fromisoformat(metadados["fim"])
    arquivos = sorted((cache / "textos").glob("*.txt"))
    if len(arquivos) != metadados["total"]:
        raise ValueError(f"cobertura incompleta: {len(arquivos)} de {metadados['total']}")

    contratacoes = []
    documentos = []
    for arquivo in arquivos:
        meta = json.loads(arquivo.with_suffix(".json").read_text("utf-8"))
        bruto = arquivo.read_bytes()
        sha256 = hashlib.sha256(bruto).hexdigest()
        if sha256 != meta["sha256_texto"]:
            raise ValueError(f"hash divergente: {arquivo.name}")
        data = date.fromisoformat(meta["data"])
        if not inicio <= data <= fim:
            raise ValueError(f"documento fora do período: {meta['data']}")
        texto = bruto.decode("utf-8")
        suplemento = re.search(r"SUPLEMENTO\s+N[º°]\s*(\d+)", texto[:5000], re.I)
        documentos.append({
            "data": meta["data"], "edicao": str(meta["edicao"]),
            "tipo": "suplemento" if suplemento else "principal",
            "suplemento": int(suplemento.group(1)) if suplemento else None,
            "url": meta["url"], "txt_url": meta["txt_url"],
            "sha256": sha256, "checksum_qd": meta["checksum_qd"],
        })
        for c in extrair_contratacoes_curitiba(
                texto, meta["data"], meta["url"], str(meta["edicao"])):
            c["municipio_ibge"] = "4106902"
            contratacoes.append(c)

    antes = len(contratacoes)
    contratacoes = deduplicar_republicacoes(contratacoes)
    saida.mkdir(parents=True, exist_ok=True)
    destino = saida / "contratacoes-4106902.jsonl"
    destino.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n"
                               for c in contratacoes), "utf-8")

    documentos.sort(key=lambda d: d["suplemento"] or 0)
    documentos.sort(key=lambda d: (d["data"], int(d["edicao"])), reverse=True)
    principais = sum(d["tipo"] == "principal" for d in documentos)
    cobertura = {
        "fonte": "Diário Oficial Eletrônico de Curitiba — Querido Diário/OKBR",
        "fonte_oficial": "https://legisladocexterno.curitiba.pr.gov.br/DiarioConsultaExterna_Pesquisa.aspx",
        "api": "https://api.queridodiario.org.br/gazettes",
        "municipio_ibge": "4106902",
        "primeira_data": metadados["inicio"], "ultima_data": metadados["fim"],
        "periodo_dias": (fim - inicio).days + 1,
        "documentos_pesquisados": len(documentos),
        "edicoes_pesquisadas": len(documentos),
        "edicoes_principais": principais,
        "suplementos": len(documentos) - principais,
        "edicoes_com_secao": len(documentos),
        "registros_conclusivos": len(contratacoes),
        "atos_extraidos_antes_deduplicacao": antes,
        "republicacoes_deduplicadas": antes - len(contratacoes),
        "cnpjs_com_digito_invalido": sum(c.get("cnpj_valido") is False for c in contratacoes),
        "bytes_textos_verificados": sum((cache / "textos" / (d["checksum_qd"] + ".txt")).stat().st_size
                                        for d in documentos),
        "erros": 0,
        "metodo": ("Edições principais e suplementos; somente avisos de contrato com um objeto "
                   "e homologações com valor global explícito. Aditivos, reajustes, prorrogações, alterações contratuais, "
                   "retificações, apostilamentos, rescisões, registros de preços, convênios, autorizações "
                   "de uso e blocos ambíguos ficam fora. Republicações só são unidas quando "
                   "explícitas e com processo, CNPJ, modalidade e valor coincidentes."),
        "integridade": "sha256 calculado sobre o TXT; checksum_qd identifica o PDF no Querido Diário.",
        "limitacoes": [
            "Valores de atos publicados, não pagamentos executados.",
            "A extração conservadora pode omitir atos válidos; o total não representa todo o gasto municipal.",
            "A edição de 18/12/2026 não estava indexada na coleta; o período termina em 17/12/2026.",
            "Edição principal e suplementos compartilham o mesmo número de edição.",
            "Os identificadores CTBA combinam hash do documento e posição; não são códigos oficiais dos atos.",
        ],
        "edicoes": documentos,
    }
    if cobertura["cnpjs_com_digito_invalido"]:
        cobertura["limitacoes"].append(
            f"CNPJs com dígito verificador inconsistente: {cobertura['cnpjs_com_digito_invalido']}. "
            "O identificador foi preservado como publicado e marcado para conferência, sem correção por suposição.")
    (saida / "cobertura-4106902.json").write_text(
        json.dumps(cobertura, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return {"documentos": len(documentos), "principais": principais,
            "suplementos": len(documentos) - principais, "atos": len(contratacoes),
            "deduplicados": antes - len(contratacoes),
            "valor_total": round(sum(c["valor"] for c in contratacoes), 2)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(processar(args.cache, args.saida), ensure_ascii=False, indent=2))
