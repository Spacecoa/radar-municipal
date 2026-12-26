"""Testes da fase 2 do extrator com amostra no estilo dos diários do Paraná.

Uso: python tests/test_extrator_pr.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar.extrator_llm import extrair_contratacoes_v2, _bloco_ambiguo
from radar.extrator import extrair_contratacoes_amp, _campo_contratada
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
    # força o segundo bloco a ser ambíguo removendo "adesão" do regex-alvo?
    # adesão É capturada pelo regex; simular bloco que escapou:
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


def teste_amp_contrato_sem_misturar_contratante():
    texto = """RESUMO DE CONTRATO Nº 05/2026
    Modalidade: Inexigibilidade de licitação.
    CONTRATANTE: Câmara Municipal. CNPJ: 79.093.241/0001-82.
    3. CONTRATADA Razão social: Riole – Eletrônica Ltda.
    CNPJ: 76.617.927/0001-37.
    Objeto: Suporte técnico de software e hardware.
    Valor global: R$ 160.429,20. Valor mensal: R$ 2.673,82.
    Código Identificador:9E123FA8"""
    cs = extrair_contratacoes_amp(texto, "2026-12-18", "https://fonte", "3681")
    assert len(cs) == 1
    assert cs[0]["valor"] == 160429.20
    assert cs[0]["cnpj"] == "76.617.927/0001-37"
    assert cs[0]["fornecedor"] == "Riole – Eletrônica Ltda."
    assert cs[0]["fonte_url"] == "https://fonte" and cs[0]["edicao"] == "3681"
    print("OK  AMP: valor global e CNPJ da contratada, sem misturar contratante")


def teste_amp_homologacao_consolidada():
    texto = """PREGÃO ELETRÔNICO Nº 027/2026 - HOMOLOGAÇÃO
    cujo objeto trata-se de equipamentos de informática.
    EMPRESA VENCEDORA: A LTDA com os itens 1 e 2 no valor total de R$ 14.369,00.
    B LTDA com os itens 3 e 5 no valor total de R$ 20.378,96.
    VALOR TOTAL DE R$ 34.747,96. Código Identificador:FF13DEE0"""
    cs = extrair_contratacoes_amp(texto)
    assert len(cs) == 1 and cs[0]["valor"] == 34747.96
    assert cs[0]["fornecedor"] is None and cs[0]["cnpj"] is None
    assert cs[0]["natureza_valor"] == "total consolidado"

    # O valor global prevalece sobre totais por item; com várias contratadas,
    # o total não pode ser atribuído ao primeiro fornecedor do texto.
    varias = """TERMO DE RATIFICAÇÃO E HOMOLOGAÇÃO. DISPENSA DE LICITAÇÃO.
    HOMOLOGANDO o procedimento às licitantes vencedoras pelo valor global de
    R$ 19.824,60, distribuído por item. Contratada: A LTDA. CNPJ: 11.111.111/0001-11.
    Valor Total: R$ 15.693,60. Contratada: B LTDA. CNPJ: 22.222.222/0001-22.
    Valor Total: R$ 3.263,00. Contratada: C LTDA. Valor Total: R$ 868,00.
    Código Identificador:7450BB9C"""
    cs = extrair_contratacoes_amp(varias)
    assert len(cs) == 1 and cs[0]["valor"] == 19824.60
    assert cs[0]["natureza_valor"] == "global"
    assert cs[0]["fornecedor"] is None and cs[0]["cnpj"] is None

    # Com uma única vencedora, o mesmo valor global mantém a atribuição.
    unica = """TERMO DE RATIFICAÇÃO E HOMOLOGAÇÃO - DISPENSA Nº 014/2026.
    HOMOLOGO o certame da licitante vencedora pelo valor global de R$ 9.033,60.
    EMPRESA VENCEDORA: OMC Indústria e Comércio de Móveis Ltda.
    CNPJ: 57.398.917/0001-03. Item 01. Valor Total: R$ 6.009,60.
    Item 02. Valor Total: R$ 3.024,00. Código Identificador:A4097C7D"""
    cs = extrair_contratacoes_amp(unica)
    assert len(cs) == 1 and cs[0]["valor"] == 9033.60
    assert cs[0]["fornecedor"] == "OMC Indústria e Comércio de Móveis Ltda."
    assert cs[0]["cnpj"] == "57.398.917/0001-03"
    print("OK  AMP: homologação usa total consolidado, sem atribuí-lo a um vencedor")


def teste_amp_rejeita_ambiguo_e_errata():
    ambiguo = """EXTRATO DE CONTRATO. Modalidade: Dispensa de licitação.
    Valor global: R$ 10.000,00. Valor global: R$ 20.000,00.
    Código Identificador:AAAA1111"""
    errata = """ERRATA - EXTRATO DE CONTRATO. Dispensa de licitação.
    Valor global: R$ 10.000,00. Código Identificador:BBBB2222"""
    aditivo = """EXTRATO DE ADITIVO 01 AO CONTRATO Nº 1/2026.
    Dispensa de licitação. Valor total: R$ 50.000,00.
    Código Identificador:CCCC3333"""
    ata = """ATA DE REGISTRO DE PREÇOS - PREGÃO ELETRÔNICO Nº 68/2026.
    HOMOLOGAÇÃO. Valor total: R$ 1.849.500,00.
    Código Identificador:DDDD4444"""
    autorizacao = """AUTORIZAÇÃO DE DISPENSA DE LICITAÇÃO Nº 52/2026.
    EXTRATO. Valor da contratação: R$ 140.230,00.
    Código Identificador:EEEE5555"""
    justificativa = """EXTRATO DA JUSTIFICATIVA - INEXIGIBILIDADE.
    Valor total: R$ 20.000,00. Código Identificador:FFFF6666"""
    assert extrair_contratacoes_amp(ambiguo) == []
    assert extrair_contratacoes_amp(errata) == []
    assert extrair_contratacoes_amp(aditivo) == []
    assert extrair_contratacoes_amp(ata) == []
    assert extrair_contratacoes_amp(autorizacao) == []
    assert extrair_contratacoes_amp(justificativa) == []
    print("OK  AMP: só atos conclusivos entram; potenciais e ambíguos ficam fora")


def teste_amp_contratada_sem_cnpj_nao_engole_objeto():
    """Regressão 2026-12-21 (ato real 42A38125, Paranaguá): sem CNPJ após o
    nome da contratada, o fallback não pode capturar o texto do OBJETO."""
    ato = """EXTRATO DO CONTRATO Nº 04/2026
    MODALIDADE: Pregão Eletrônico nº 011/2025.
    CONTRATANTE: CÂMARA MUNICIPAL DE PARANAGUÁ.
    CONTRATADA: HERA LICITA LTDA.
    OBJETO: Contratação de empresa especializada para fornecimento de itens.
    VALOR TOTAL: R$ 4.647,36
    Código Identificador:AAAA1111"""
    cs = extrair_contratacoes_amp(ato)
    assert len(cs) == 1, cs
    assert cs[0]["fornecedor"] == "HERA LICITA LTDA.", cs[0]["fornecedor"]
    assert cs[0]["valor"] == 4647.36
    print("OK  AMP: contratada sem CNPJ não engole o objeto")


def teste_amp_limpa_nome_casos_reais():
    """Regressão 2026-12-21: vazamentos reais do recorte anual da AMP."""
    casos = [
        ("CONTRATADA: A PAGINA DISTRIBUIDORA DE LIVROS LTDA– 01.795.809/0001-10. VALOR TOTAL: R$ 1.042.570,00",
         "A PAGINA DISTRIBUIDORA DE LIVROS LTDA"),
        ("CONTRATADA: NORDICA VEICULOS S.A.CNPJ. 77.997.187/0001-74 VALOR: R$ 650.000,00",
         "NORDICA VEICULOS S.A"),
        ("CONTRATADA: COMERCIAL VANGUARDEIRA EIRELI,CNPJ. 10.942.831/0001-36 Lote: 02 - Valor R$ 9.492,00",
         "COMERCIAL VANGUARDEIRA EIRELI"),
        ("CONTRATADA: PONTOTECH COMERCIO E DESENVOLVIMENTO DE SOFTWARE LTDA - MЕ ОВЈЕТО: Contratação de empresa",
         "PONTOTECH COMERCIO E DESENVOLVIMENTO DE SOFTWARE LTDA"),
        ("CONTRATADA: INSTITUTO NEGÓCIOS PÚBLICOS DO BRASIL ESTUDOS E PESQUISAS NA ADMINISTRAÇÃO PÚBLICA LTDA.",
         "INSTITUTO NEGÓCIOS PÚBLICOS DO BRASIL ESTUDOS E PESQUISAS NA ADMINISTRAÇÃO PÚBLICA LTDA."),
        ("CONTRATADA: ABNE DE ARRUDA MAIA. OBJETO: serviços.",
         "ABNE DE ARRUDA MAIA."),
    ]
    for trecho, esperado in casos:
        nome, _ = _campo_contratada(trecho)
        assert nome == esperado, (trecho[:40], nome, esperado)
    print("OK  AMP: limpeza do nome da contratada (6 casos reais)")


if __name__ == "__main__":
    teste_municipios_pr()
    teste_bloco_ambiguo()
    teste_extrator_v2_sem_llm()
    teste_extrator_v2_com_llm()
    teste_llm_quebrado_nao_derruba()
    teste_amp_contrato_sem_misturar_contratante()
    teste_amp_homologacao_consolidada()
    teste_amp_rejeita_ambiguo_e_errata()
    teste_amp_contratada_sem_cnpj_nao_engole_objeto()
    teste_amp_limpa_nome_casos_reais()
    print("\nTodos os testes da fase 2 passaram.")
