"""Testes do pipeline completo (sem rede, sem WhatsApp).

Uso: python tests/test_pipeline.py
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar import pipeline
from radar.fontes import fatia_municipio

DADOS_TESTE = Path("/tmp/teste_pipeline_dados")

DIARIO = """
Dispensa de licitação nº 12/2026. Contratada: EMPRESA ALPHA LTDA,
CNPJ 11.222.333/0001-44. Objeto: compra de material de merenda escolar.
Valor total: R$ 58.900,00.

Dispensa de licitação nº 15/2026. Contratada: EMPRESA ALPHA LTDA,
CNPJ 11.222.333/0001-44. Objeto: compra de material de limpeza.
Valor total: R$ 62.100,00.
"""

EDICAO_AMP = """
DIÁRIO OFICIAL DOS MUNICÍPIOS — EDIÇÃO 3681
PREFEITURA MUNICIPAL DE COLOMBO
Dispensa de licitação nº 12/2026. Valor: R$ 58.900,00.
CNPJ 11.222.333/0001-44.
PREFEITURA MUNICIPAL DE PARANAGUÁ
Pregão eletrônico nº 3/2026. Valor: R$ 180.000,00.
"""


def limpar():
    shutil.rmtree(DADOS_TESTE, ignore_errors=True)
    pipeline.DADOS = DADOS_TESTE


def teste_processar_dedup_e_idempotente():
    limpar()
    diarios = [{"data": "2026-12-17", "fonte": "querido-diario"}]
    baixar = lambda d: DIARIO
    r1 = pipeline.processar_municipio("4105805", diarios, baixar,
                                      "Colombo", dados=DADOS_TESTE)
    assert r1["n_contratacoes_novas"] == 2, r1
    assert r1["n_anomalias"] == 2, "fracionamento + concentração esperados"
    assert "PERGUNTA" in r1["texto_alerta"]

    # Roda de novo com o mesmo diário: nada novo entra, alerta não repete
    r2 = pipeline.processar_municipio("4105805", diarios, baixar,
                                      "Colombo", dados=DADOS_TESTE)
    assert r2["n_contratacoes_novas"] == 0, "dedup falhou"
    assert r2["n_anomalias"] == 0, "alerta repetido (idempotência falhou)"
    assert "nenhuma anomalia" in r2["texto_alerta"]
    print("OK  pipeline: dedup + alerta idempotente entre rodadas")


def teste_fatia_municipio():
    colombo = fatia_municipio(EDICAO_AMP, "Colombo")
    assert "58.900" in colombo and "180.000" not in colombo
    paranagua = fatia_municipio(EDICAO_AMP, "Paranaguá")
    assert "180.000" in paranagua
    assert fatia_municipio(EDICAO_AMP, "Londrina") == "", \
        "município ausente: retornar vazio, nunca inventar"
    print("OK  fontes: fatia da edição AMP por município")


def teste_municipios_sem_diario():
    limpar()
    r = pipeline.processar_municipio("4105805", [], lambda d: DIARIO,
                                     "Colombo", dados=DADOS_TESTE)
    assert r["n_contratacoes_novas"] == 0 and r["n_anomalias"] == 0
    print("OK  pipeline: sem diários não inventa anomalia")


if __name__ == "__main__":
    teste_processar_dedup_e_idempotente()
    teste_fatia_municipio()
    teste_municipios_sem_diario()
    limpar()
    print("\nTodos os testes do pipeline passaram.")
