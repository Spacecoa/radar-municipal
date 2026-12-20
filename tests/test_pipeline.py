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
    assert r1["n_anomalias"] == 1, "só fracionamento (amostra pequena não dispara concentração)"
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
    # menção solta ao nome no ato de OUTRO município não pode abrir seção
    texto_mencao = ("PREFEITURA MUNICIPAL DE MANDAGUARI\n"
                    "Contrato com firma de Paranaguá/PR. Valor: R$ 12.350,00.\n"
                    "PREFEITURA MUNICIPAL DE COLOMBO\n"
                    "Dispensa de licitação. Valor: R$ 58.900,00.")
    fatia = fatia_municipio(texto_mencao, "Paranaguá")
    assert fatia == "", "menção no texto alheio não pode virar seção do município"
    col = fatia_municipio(texto_mencao, "Colombo")
    assert "58.900" in col and "Mandaguari" not in col
    print("OK  fontes: fatia por cabeçalho oficial (menção solta ignorada)")


def teste_concentracao_antirruido():
    from radar import anomalias
    uma = [{"cnpj": "11.111.111/0001-11", "valor": 500_000.0,
            "modalidade": "dispensa", "data_diario": "2026-12-18"}]
    assert anomalias.concentracao(uma) == [], "1 contratação = 100% é trivial"
    mesmo_cnpj = [dict(c, valor=200_000.0) for c in uma * 3]
    assert anomalias.concentracao(mesmo_cnpj) == [], "1 fornecedor só = 100% trivial"
    dois = [
        {"cnpj": "11.111.111/0001-11", "valor": 300_000.0, "modalidade": "dispensa"},
        {"cnpj": "11.111.111/0001-11", "valor": 200_000.0, "modalidade": "dispensa"},
        {"cnpj": "22.222.222/0001-22", "valor": 50_000.0, "modalidade": "pregão"},
    ]
    alertas = anomalias.concentracao(dois)
    assert len(alertas) == 1 and alertas[0]["cnpj"].startswith("11."), \
        "com amostra válida, concentração deve ser detectada"
    print("OK  anomalias: concentração sem alerta trivial de 100%")


def teste_municipios_sem_diario():
    limpar()
    r = pipeline.processar_municipio("4105805", [], lambda d: DIARIO,
                                     "Colombo", dados=DADOS_TESTE)
    assert r["n_contratacoes_novas"] == 0 and r["n_anomalias"] == 0
    print("OK  pipeline: sem diários não inventa anomalia")


def teste_pipeline_amp_conservador():
    limpar()
    texto = """RESUMO DE CONTRATO Nº 8/2026. Dispensa de licitação.
    CONTRATADA Razão social: EMPRESA BETA LTDA. CNPJ: 22.222.222/0001-22.
    Objeto: manutenção de equipamentos. Valor global: R$ 42.500,00.
    Código Identificador:ABC12345"""
    diarios = [{"data": "2026-12-18", "fonte": "agregador-pr",
                "url": "https://fonte-oficial", "numero_edicao": 3681}]
    r = pipeline.processar_municipio("4105805", diarios, lambda d: texto,
                                     "Colombo", dados=DADOS_TESTE)
    cs = pipeline.carregar_contratacoes("4105805", DADOS_TESTE)
    assert r["n_contratacoes_novas"] == 1 and len(cs) == 1
    assert cs[0]["fonte_extracao"] == "amp-alta-confianca"
    assert cs[0]["fonte_url"] == "https://fonte-oficial"
    assert cs[0]["edicao"] == "3681"
    print("OK  pipeline: AMP usa extrator conclusivo e preserva a fonte")


if __name__ == "__main__":
    teste_processar_dedup_e_idempotente()
    teste_fatia_municipio()
    teste_concentracao_antirruido()
    teste_municipios_sem_diario()
    teste_pipeline_amp_conservador()
    limpar()
    print("\nTodos os testes do pipeline passaram.")
