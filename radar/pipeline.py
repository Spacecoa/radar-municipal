"""Pipeline completo do Radar Municipal.

Liga as peças: diários coletados → extração de contratações → detecção de
anomalias sobre o histórico → texto de alerta para WhatsApp.

Persistência deliberadamente simples (JSONL por município), compatível com
VPS barata e auditoria cidadã:
    dados/contratacoes-{ibge}.jsonl   — uma contratação por linha, sem duplicar
    dados/alertas_enviados.json       — hashes de alertas já enviados

Toda função recebe dependências injetáveis — testes sem rede nem WhatsApp.
"""
import hashlib
import json
import os
from pathlib import Path

from radar import anomalias, alertas
from radar.extrator import extrair_contratacoes_amp
from radar.extrator_curitiba import extrair_contratacoes_curitiba
from radar.extrator_llm import extrair_contratacoes_v2

DADOS = Path(os.getenv("RADAR_DADOS", "dados"))


def _chave(contratacao: dict) -> str:
    """Identidade da contratação p/ deduplicar reprocessamentos."""
    base = "|".join(str(contratacao.get(k) or "")
                    for k in ("municipio_ibge", "data_diario", "cnpj",
                              "valor", "modalidade"))
    base += "|" + (contratacao.get("objeto") or "")[:80]
    return hashlib.sha256(base.encode()).hexdigest()[:16]


def carregar_contratacoes(codigo_ibge: str, dados: Path = DADOS) -> list[dict]:
    caminho = dados / f"contratacoes-{codigo_ibge}.jsonl"
    if not caminho.exists():
        return []
    return [json.loads(l) for l in caminho.read_text("utf-8").splitlines() if l]


def gravar_novas(contratacoes: list[dict], codigo_ibge: str,
                 dados: Path = DADOS) -> int:
    """Acrescenta só o que ainda não existe. Retorna quantas entraram."""
    dados.mkdir(parents=True, exist_ok=True)
    caminho = dados / f"contratacoes-{codigo_ibge}.jsonl"
    existentes = {_chave(c) for c in carregar_contratacoes(codigo_ibge, dados)}
    novas = [c for c in contratacoes if _chave(c) not in existentes]
    if novas:
        with caminho.open("a", encoding="utf-8") as f:
            for c in novas:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
    return len(novas)


def _hash_alerta(alerta: dict, codigo_ibge: str) -> str:
    base = f"{codigo_ibge}|{alerta.get('tipo')}|{alerta.get('cnpj') or alerta.get('mes')}"
    return hashlib.sha256(base.encode()).hexdigest()[:16]


def filtrar_enviados(novos: list[dict], codigo_ibge: str,
                     dados: Path = DADOS) -> list[dict]:
    """Descarta alertas idênticos já enviados (idempotência do cron)."""
    caminho = dados / "alertas_enviados.json"
    enviados = set(json.loads(caminho.read_text("utf-8"))) if caminho.exists() else set()
    frescos = [a for a in novos if _hash_alerta(a, codigo_ibge) not in enviados]
    if frescos:
        enviados |= {_hash_alerta(a, codigo_ibge) for a in frescos}
        dados.mkdir(parents=True, exist_ok=True)
        caminho.write_text(json.dumps(sorted(enviados), indent=1), "utf-8")
    return frescos


def processar_municipio(codigo_ibge: str, diarios: list[dict],
                        baixar_texto_fn, municipio_nome: str = "",
                        llm=None, dados: Path = DADOS) -> dict:
    """Roda o pipeline de um município sobre os diários coletados.

    Retorna {n_contratacoes_novas, n_anomalias, texto_alerta}.
    O envio em si fica fora daqui: quem chama decide para qual número.
    """
    n_novas = 0
    for d in diarios:
        texto = baixar_texto_fn(d)
        if not texto:
            continue
        if d.get("fonte") == "agregador-pr":
            cs = extrair_contratacoes_amp(
                texto, d.get("data", ""), d.get("url", ""), d.get("numero_edicao", ""))
        elif codigo_ibge == "4106902" and d.get("fonte") == "querido-diario":
            cs = extrair_contratacoes_curitiba(
                texto, d.get("data", ""), d.get("url", ""), d.get("numero_edicao", ""))
        else:
            cs = extrair_contratacoes_v2(texto, d.get("data", ""), llm=llm)
        for c in cs:
            c["municipio_ibge"] = codigo_ibge
        n_novas += gravar_novas(cs, codigo_ibge, dados)
    historico = carregar_contratacoes(codigo_ibge, dados)
    detectadas = anomalias.detectar(historico)
    frescas = filtrar_enviados(detectadas, codigo_ibge, dados)
    texto_alerta = alertas.resumir(frescas, municipio_nome or codigo_ibge)
    return {"n_contratacoes_novas": n_novas,
            "n_anomalias": len(frescas),
            "texto_alerta": texto_alerta}
