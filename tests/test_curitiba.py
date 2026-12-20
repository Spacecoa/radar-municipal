"""Regressões do recorte anual de Curitiba e da paginação do Querido Diário."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar.coletor import buscar_diarios
from radar.extrator_curitiba import (extrair_contratacoes_curitiba,
                                      deduplicar_republicacoes, _cnpj_valido)
from radar import pipeline

URL = "https://data.queridodiario.ok.org.br/4106902/2026-03-24/" + "a" * 40 + ".pdf"


def teste_contrato_nao_captura_ato_seguinte():
    texto = """CONTRATOS - AVISO DE PUBLICAÇÃO Nº 1
A Pars S.A. resolve tornar público o extrato abaixo:
Origem: Inexigibilidade nº 14/2026.
Contratada: Swile do Brasil S.A
Objeto: Prestação de serviços de auxílio alimentação e refeição.
Valor: R$ 1.888.718,40
Pars S.A., 24 de março de 2026.
CONTRATOS - AVISO DE PUBLICAÇÃO Nº 2
Dispensa de licitação.
Objeto: outro contrato.
Valor: R$ 999.999,00.
Outro órgão, 24 de março de 2026."""
    cs = extrair_contratacoes_curitiba(texto, "2026-03-24", URL, 55)
    assert len(cs) == 2
    assert cs[0]["valor"] == 1888718.40
    assert cs[0]["fornecedor"] == "Swile do Brasil S.A"
    assert cs[0]["edicao"] == "55" and cs[0]["fonte_url"] == URL
    assert cs[0]["identificador_ato"].startswith("CTBA-aaaaaaaaaaaa-")
    print("OK  Curitiba: contrato preserva valor, fornecedor, edição e fonte")


def teste_homologacao_sem_cifrao_e_cabecalho_de_pagina():
    texto = """TERMO DE ADJUDICAÇÃO/HOMOLOGAÇÃO
CONCORRÊNCIA PÚBLICA Nº 1/2026
PAE Nº 01-202705/2025
OBJETO: Execução de obras do conjunto habitacional.
DIÁRIO OFICIAL ELETRÔNICO
CURITIBA, QUINTA-FEIRA, 8 DE OUTUBRO DE 2026
ADJUDICO o objeto à empresa BRX CONSTRUTORA E INCORPORADORA
inscrita no CNPJ sob nº 07.544.850/0001-08, pelo valor global de 30.358.610,71.
HOMOLOGO a licitação.
Companhia de Habitação Popular de Curitiba, 8 de outubro de 2026.
AUTORIZAÇÃO
Processo Administrativo: 99-999999/2026
Inexigibilidade. Objeto: ato posterior. Valor: R$ 30.000,00
Fundação, 8 de outubro de 2026."""
    cs = extrair_contratacoes_curitiba(texto, "2026-10-08", URL, 188)
    assert len(cs) == 1 and cs[0]["valor"] == 30358610.71
    assert cs[0]["fornecedor"] == "BRX CONSTRUTORA E INCORPORADORA"
    assert cs[0]["cnpj"] == "07.544.850/0001-08"
    assert cs[0]["processo"] == "01-202705/2025"
    assert "conjunto habitacional" in cs[0]["objeto"]
    print("OK  Curitiba: homologação sem R$ não toma valor de ato posterior")


def teste_exclusoes_e_aviso_com_varios_objetos():
    aditivo = """CONTRATOS - AVISO DE PUBLICAÇÃO Nº 9
Concorrência Pública nº 08/2023. Extrato de aditivo.
Objeto: projeto de engenharia. Valor: R$ 38.699,50
O valor global da contratação passa de R$ 2.705.126,65 para R$ 2.743.826,15.
Instituto, 23 de março de 2026."""
    varios = """CONTRATOS - AVISO DE PUBLICAÇÃO Nº 46
Inexigibilidade. Objeto: autorização de uso de espaço público.
Objeto: apresentação artística. Valor: R$ 360,00
Fundação, 25 de maio de 2026."""
    registro = """TERMO DE ADJUDICAÇÃO/HOMOLOGAÇÃO
PREGÃO ELETRÔNICO Nº 3/2026
Objeto: Registro de Preços para aquisição parcelada de equipamentos.
Valor global de R$ 259.689,00.
Câmara Municipal, 2 de junho de 2026."""
    alteracao = """CONTRATOS - AVISO DE PUBLICAÇÃO Nº 10
Dispensa nº 001/2022.
Objeto: Prorrogação da vigência contratual com reajuste pelo IPCA.
Valor: R$ 305.947,67
Instituto, 20 de fevereiro de 2026."""
    assert extrair_contratacoes_curitiba(aditivo) == []
    assert extrair_contratacoes_curitiba(varios) == []
    assert extrair_contratacoes_curitiba(registro) == []
    assert extrair_contratacoes_curitiba(alteracao) == []
    print("OK  Curitiba: aditivos, alterações, registros e avisos ambíguos ficam fora")


def teste_homologacao_sem_atribuicao_indevida():
    texto = """TERMO DE ADJUDICAÇÃO/HOMOLOGAÇÃO
CONCORRÊNCIA ELETRÔNICA Nº 4/2026
Objeto: execução de obras por lotes.
Adjudico o objeto à empresa abaixo mencionada, permanecendo sob análise
e julgamento outro lote. HOMOLOGO esta licitação.
EMPRESA: CONSTRUTORA EXEMPLO LTDA. CNPJ: 11.222.333/0001-44
VALOR GLOBAL: R$ 49.800.615,67
Secretaria, 9 de dezembro de 2026."""
    cs = extrair_contratacoes_curitiba(texto)
    assert len(cs) == 1 and cs[0]["fornecedor"] is None and cs[0]["cnpj"] is None
    print("OK  Curitiba: total por lote não recebe fornecedor ambíguo")


def teste_modalidade_de_miolo_alheio_e_rejeitada():
    texto = """TERMO DE ADJUDICAÇÃO/HOMOLOGAÇÃO - PL
PROPONENTE VALOR (R$) SUP
OUTRA EMPRESA 5.760,00 01-204624/2026
MAIS UMA EMPRESA 5.760,00 01-204629/2026
COMPANHIA DE HABITAÇÃO POPULAR DE CURITIBA
DISPENSA DE LICITAÇÃO Nº 28/2026 – COHAB-CT
URBS - URBANIZAÇÃO DE CURITIBA S.A.
DIÁRIO OFICIAL ELETRÔNICO
CURITIBA, QUARTA-FEIRA, 12 DE AGOSTO DE 2026
Da análise do PROCESSO relativo ao Procedimento Licitatório URBS nº 006/2025,
verifica-se a regularidade do procedimento para execução de obra.
ADJUDICO o objeto ao licitante abaixo relacionado:
METALÚRGICA EXEMPLO LTDA.
Valor: R$ 6.535.632,58
URBS, 12 de agosto de 2026."""
    assert extrair_contratacoes_curitiba(texto) == []
    print("OK  Curitiba: modalidade de miolo alheio não classifica homologação")


def teste_deduplica_somente_republicacao_explicita():
    base = {"processo": "01-284304/2025", "cnpj": "18.091.212/0001-97",
            "modalidade": "concorrência", "valor": 2831390.25,
            "edicao": "38", "fonte_url": "https://x/original.pdf",
            "identificador_ato": "CTBA-original"}
    original = dict(base, data_diario="2026-02-27", republicacao=False)
    posterior = dict(base, data_diario="2026-03-02", edicao="39",
                     fonte_url="https://x/republicado.pdf",
                     identificador_ato="CTBA-republicado", republicacao=True)
    dedup = deduplicar_republicacoes([original, posterior])
    assert len(dedup) == 1 and dedup[0]["edicao"] == "39"
    assert len(dedup[0]["publicacoes"]) == 2
    # Sem a declaração explícita, a coincidência não autoriza apagar um ato.
    posterior["republicacao"] = False
    assert len(deduplicar_republicacoes([original, posterior])) == 2
    print("OK  Curitiba: republicação explícita substitui a versão anterior")


def teste_cnpj_invalido_permanece_rastreavel_e_marcado():
    texto = """CONTRATOS - AVISO DE PUBLICAÇÃO Nº 45
Pregão Eletrônico nº 49/2026.
Partes: Município de Curitiba
ATIVA LOCAÇÕES LTDA – CNPJ 02.580.316/0001-48
Objeto: locação de cabines sanitárias.
Valor Global: R$ 594.333,90
Instituto Municipal de Turismo, 14 de setembro de 2026."""
    cs = extrair_contratacoes_curitiba(texto)
    assert len(cs) == 1 and cs[0]["cnpj"] == "02.580.316/0001-48"
    assert cs[0]["cnpj_valido"] is False
    # Restos 0 e 1 geram dígito 0; o resto 0 não pode virar dígito 1.
    assert _cnpj_valido("12.516.188/0001-04") is True
    assert _cnpj_valido("06.134.559/0001-90") is True
    assert _cnpj_valido(None) is None
    print("OK  Curitiba: CNPJ inconsistente é preservado e marcado, nunca corrigido")


class ClientePaginado:
    def __init__(self):
        self.offsets = []

    def get(self, url, **kw):
        params = kw["params"]
        assert "sort_by" not in params and params["size"] == 50
        self.offsets.append(params.get("offset", 0))
        paginas = {
            0: [{"date": "2026-12-10", "url": "https://x/a.pdf", "edition": "10"},
                {"date": "2026-12-12", "url": "https://x/b.pdf", "edition_number": "12"}],
            2: [{"date": "2026-12-11", "url": "https://x/c.pdf"},
                {"date": "2026-12-12", "url": "https://x/b.pdf"}],
        }
        class Resposta:
            def raise_for_status(self):
                pass
            def json(self):
                return {"total_gazettes": 4, "gazettes": paginas[params.get("offset", 0)]}
        return Resposta()


def teste_coletor_pagina_deduplica_e_ordena_localmente():
    cliente = ClientePaginado()
    ds = buscar_diarios("4106902", cliente=cliente)
    assert cliente.offsets == [0, 2]
    assert [d["date"] for d in ds] == ["2026-12-12", "2026-12-11", "2026-12-10"]
    assert len({d["url"] for d in ds}) == 3
    print("OK  coletor: paginação sem sort remoto, deduplicação e ordem local")


def teste_pipeline_usa_extrator_de_curitiba():
    texto = """CONTRATOS - AVISO DE PUBLICAÇÃO Nº 70
Pregão Eletrônico nº 08/2026.
Partes: Município de Curitiba
EMPRESA EXEMPLO LTDA – CNPJ 45.977.864/0001-04
Objeto: locação de decoração natalina.
Valor Global: R$ 692.018,00
Instituto Municipal de Turismo, 19 de novembro de 2026."""
    with tempfile.TemporaryDirectory() as tmp:
        diario = {"data": "2026-11-23", "fonte": "querido-diario",
                  "url": URL, "numero_edicao": 216}
        r = pipeline.processar_municipio("4106902", [diario], lambda d: texto,
                                         "Curitiba", dados=Path(tmp))
        cs = pipeline.carregar_contratacoes("4106902", Path(tmp))
        assert r["n_contratacoes_novas"] == 1 and len(cs) == 1
        assert cs[0]["fonte_extracao"] == "curitiba-alta-confianca"
        assert cs[0]["edicao"] == "216" and cs[0]["municipio_ibge"] == "4106902"
    print("OK  pipeline: Curitiba usa o extrator específico e conserva a edição")


if __name__ == "__main__":
    teste_contrato_nao_captura_ato_seguinte()
    teste_homologacao_sem_cifrao_e_cabecalho_de_pagina()
    teste_exclusoes_e_aviso_com_varios_objetos()
    teste_homologacao_sem_atribuicao_indevida()
    teste_modalidade_de_miolo_alheio_e_rejeitada()
    teste_deduplica_somente_republicacao_explicita()
    teste_cnpj_invalido_permanece_rastreavel_e_marcado()
    teste_coletor_pagina_deduplica_e_ordena_localmente()
    teste_pipeline_usa_extrator_de_curitiba()
    print("\nTodos os testes de Curitiba passaram.")
