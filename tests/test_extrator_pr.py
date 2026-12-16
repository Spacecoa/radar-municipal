"""Testes da fase 2 do extrator com amostra no estilo dos diários do Paraná.

Uso: python tests/test_extrator_pr.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar.extrator_llm import extrair_contratacoes_v2, _bloco_ambiguo
from radar.municipios_pr import listar, PREFIXO_UF_PR

# Amostra no estilo de diários municipais paranaenses (texto corrido + tabela)
DIARIO_PR = """
MUNICÍPIO DE GUARAPUAVA — DIÁRIO OFICIAL ELETRÔNICO

EXTRATO DE CONTRATO — Contrato nº 088/2026. Processo nº 12.345/2026.
Contratante: Município de Guarapuava. Contratada: COOPERATIVA AGRO SUL LTDA,
CNPJ 12.345.678/0001-90. Modalidade: Dispensa de licitação nº 044/2026.
Objeto: aquisição de gêneros alimentícios para o Fundo Social de Solidariedade.
Valor global: R$ 58.400,00. Vigência: 12 meses.

EXTRATO DE ADESÃO — Ata de Registro de Preços nº 210/2026.
A Secretaria Municipal de Saúde registra adesão ("carona") para aquisição de
medicamentos junto à empresa FARMA PARANÁ DISTRIBUIDORA S.A., inscrita no
CNPJ sob o nº 98.765.432/0001-10, pelo valor estimado de R$ 312.750,00,
conforme processo administrativo 56.789/2026.
"""


def teste_municipios_pr():
    muns = listar()
    assert len(muns) >= 10 and all(c.startswith(PREFIXO_UF_PR) for c in muns)
    assert muns["4106902"] == "Curitiba"
    print(f"OK  municipios_pr: {len(muns)} municípios, todos com prefixo 41 (PR)")


def teste_bloco_ambiguo():
    # texto corrido com CNPJ mas sem "modalidade" explícita de forma limpa
    assert _bloco_ambiguo('empresa X CNPJ 98.765.432/0001-10 pelo valor estimado')
    print("OK  extrator_llm: bloco ambíguo detectado")


def teste_extrator_v2_sem_llm():
    cs = extrair_contratacoes_v2(DIARIO_PR, "2026-12-10")
    assert len(cs) == 2 and all(c["fonte_extracao"] == "regex" for c in cs)
    print("OK  extrator_llm: sem LLM degrada para regex puro (2 extrações)")


def teste_extrator_v2_com_llm():
    def llm_falso(trecho):
        return json.dumps({"fornecedor": "FARMA PARANÁ DISTRIBUIDORA S.A.",
                           "cnpj": "98.765.432/0001-10", "valor": 312750.00,
                           "modalidade": "carona", "objeto": "medicamentos"})
    # bloco que escapa do regex (sem modalidade nem valor no padrão):
    texto = ("A empresa FARMA PARANÁ DISTRIBUIDORA S.A., inscrita no CNPJ sob o "
             "nº 98.765.432/0001-10, fornecerá medicamentos à rede municipal.\n\n")
    cs = extrair_contratacoes_v2(texto, "2026-12-10", llm=llm_falso)
    assert len(cs) == 1 and cs[0]["fonte_extracao"] == "llm"
    assert cs[0]["valor"] == 312750.00 and cs[0]["fornecedor"]
    print("OK  extrator_llm: bloco ambíguo estruturado pelo LLM (mock)")


def teste_llm_quebrado_nao_derruba():
    def llm_ruim(trecho):
        return "não é json"
    texto = 'empresa X, CNPJ 98.765.432/0001-10, fornecerá serviços.\n\n'
    assert extrair_contratacoes_v2(texto, llm=llm_ruim) == []
    print("OK  extrator_llm: resposta inválida do LLM não derruba o pipeline")


if __name__ == "__main__":
    teste_municipios_pr()
    teste_bloco_ambiguo()
    teste_extrator_v2_sem_llm()
    teste_extrator_v2_com_llm()
    teste_llm_quebrado_nao_derruba()
    print("\nTodos os testes da fase 2 passaram.")
