"""Processa o recorte anual da AMP (cache baixado por baixar_amp_anual.py).

Uso:
    python tools/processar_amp_anual.py --cache dados/cache-amp \
        --saida dados --inicio 2025-12-18 --fim 2026-12-17

Extrai o texto de cada PDF uma única vez (cache {data}.txt), recorta a fatia
de cada município por cabeçalho oficial e aplica o extrator conservador da
AMP. Deduplica republicações pelo par (Código Identificador, valor) — a mesma
publicação repetida em outra edição conta uma vez. Nada é inventado para
completar falhas; edições sem PDF ficam de fora e são relatadas.
"""
import argparse
import hashlib
import io
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pypdf import PdfReader

from radar.extrator import extrair_contratacoes_amp
from radar.fontes import FonteAgregadorPR, fatia_municipio

METODO = (
    "Texto extraído por pypdf das edições únicas do Diário Oficial dos "
    "Municípios do Paraná (AMP); a fatia de cada município é recortada por "
    "cabeçalho oficial (PREFEITURA/CÂMARA MUNICIPAL). Entram somente atos "
    "conclusivos com valor explícito e Código Identificador; editais, "
    "autorizações, justificativas, erratas, aditivos, apostilamentos e atas "
    "de registro de preços ficam fora. Republicações do mesmo ato foram "
    "deduplicadas. Valores são atos publicados, não pagamentos executados."
)
LIMITACOES = [
    "Fornecedores e CNPJs ausentes no texto do ato ficam não identificados.",
    "A extração é conservadora e pode omitir atos válidos; os links de todas "
    "as edições permitem conferir qualquer ausência.",
    "Inconsistências da fonte são preservadas e sinalizadas, nunca corrigidas "
    "por suposição.",
    "Os valores não representam todo o gasto municipal: são os atos que "
    "passaram nos critérios acima.",
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--saida", type=Path, required=True)
    ap.add_argument("--inicio", required=True)
    ap.add_argument("--fim", required=True)
    args = ap.parse_args()
    inicio = date.fromisoformat(args.inicio)
    fim = date.fromisoformat(args.fim)
    args.saida.mkdir(parents=True, exist_ok=True)

    entidades = FonteAgregadorPR.ENTIDADES
    contratacoes = {ibge: [] for ibge in entidades}
    com_secao = {ibge: 0 for ibge in entidades}
    edicoes = []
    faltantes = []
    processadas = 0

    for meta_path in sorted(args.cache.glob("*.json")):
        meta = json.loads(meta_path.read_text("utf-8"))
        if meta.get("sem_edicao"):
            continue
        data = date.fromisoformat(meta["data"])
        if not inicio <= data <= fim:
            continue
        pdf_path = meta_path.with_suffix(".pdf")
        txt_path = meta_path.with_suffix(".txt")
        if not pdf_path.exists():
            faltantes.append(meta["data"])
            continue
        if txt_path.exists():
            texto = txt_path.read_text("utf-8")
        else:
            bruto = pdf_path.read_bytes()
            sha = hashlib.sha256(bruto).hexdigest()
            if sha != meta.get("sha256_pdf"):
                raise ValueError(f"hash divergente: {pdf_path.name}")
            leitor = PdfReader(io.BytesIO(bruto))
            texto = "\n".join(p.extract_text() or "" for p in leitor.pages)
            txt_path.write_text(texto, "utf-8")
        edicoes.append({"data": meta["data"],
                        "edicao": str(meta.get("numero_edicao") or ""),
                        "url": meta["url"]})
        for ibge, info in entidades.items():
            fatia = fatia_municipio(texto, info["nome"])
            if not fatia.strip():
                continue
            com_secao[ibge] += 1
            for c in extrair_contratacoes_amp(
                    fatia, meta["data"], meta["url"],
                    str(meta.get("numero_edicao") or "")):
                c["municipio_ibge"] = ibge
                contratacoes[ibge].append(c)
        processadas += 1
        if processadas % 25 == 0:
            print(f"... {meta['data']}: {processadas} edições processadas",
                  flush=True)

    edicoes.sort(key=lambda e: e["data"])
    print(f"EDIÇÕES NA JANELA: {len(edicoes)}; faltantes: {faltantes or 'nenhuma'}")
    for ibge, info in entidades.items():
        cs = contratacoes[ibge]
        # Deduplica republicações: mesmo Código Identificador e valor,
        # mantém a publicação mais antiga.
        vistos = {}
        dedup = []
        for c in sorted(cs, key=lambda c: (c.get("data_diario") or "")):
            chave = (c.get("identificador_ato"), round(c.get("valor") or 0, 2))
            if chave in vistos:
                continue
            vistos[chave] = True
            dedup.append(c)
        n_dedup = len(cs) - len(dedup)
        jsonl = args.saida / f"contratacoes-{ibge}.jsonl"
        jsonl.write_text("".join(
            json.dumps(c, ensure_ascii=False) + "\n" for c in dedup), "utf-8")
        cobertura = {
            "fonte": "agregador-pr",
            "primeira_data": inicio.isoformat(),
            "ultima_data": fim.isoformat(),
            "edicoes_pesquisadas": len(edicoes),
            "edicoes_com_secao": com_secao[ibge],
            "registros_conclusivos": len(dedup),
            "republicacoes_deduplicadas": n_dedup,
            "metodo": METODO,
            "limitacoes": LIMITACOES,
            "edicoes": edicoes,
        }
        (args.saida / f"cobertura-{ibge}.json").write_text(
            json.dumps(cobertura, ensure_ascii=False, indent=1), "utf-8")
        total = sum(c["valor"] for c in dedup)
        print(f"{info['nome']}: {len(dedup)} atos ({n_dedup} republicações "
              f"deduplicadas), R$ {total:,.2f}, seção em "
              f"{com_secao[ibge]}/{len(edicoes)} edições", flush=True)

    (args.saida / "cobertura-geral.json").write_text(json.dumps({
        "edicoes_pesquisadas": len(edicoes),
        "primeira_data": inicio.isoformat(),
        "ultima_data": fim.isoformat(),
    }, ensure_ascii=False, indent=1), "utf-8")
    print("FIM processamento")


if __name__ == "__main__":
    main()
