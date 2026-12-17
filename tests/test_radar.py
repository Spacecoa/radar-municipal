"""Testes do radar com API e dados mockados.

Uso: python tests/test_radar.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar import anomalias, alertas
from radar.extrator import extrair_contratacoes
from radar.coletor import buscar_diarios

DIARIO_FALSO = """
A PREFEITURA MUNICIPAL DE EXEMPLO resolve fazer dispensas de licitação.

Dispensa de licitação nº 12/2026. Contratada: EMPRESA ALPHA LTDA,
CNPJ 11.222.333/0001-44. Objeto: compra de material de merenda escolar.
Valor total: R$ 58.900,00.

Dispensa de licitação nº 15/2026. Contratada: EMPRESA ALPHA LTDA,
CNPJ 11.222.333/0001-44. Objeto: compra de material de limpeza.
Valor total: R$ 62.100,00.

Pregão eletrônico nº 3/2026. Vencedora: EMPRESA BETA SA,
CNPJ 55.666.777/0001-88. Objeto: reforma da escola municipal.
Valor: R$ 180.000,00.
"""


class ClienteFalso:
    def get(self, url, **kw):
        class R:
            status_code = 200
            def raise_for_status(self): pass
            def json(self):
                return {"gazettes": [{"date": "2026-12-10", "url": "http://x/1.pdf",
                                      "territory_id": "3550308"}]}
        return R()


def teste_coletor():
    diarios = buscar_diarios("3550308", cliente=ClienteFalso())
    assert len(diarios) == 1 and diarios[0]["territory_id"] == "3550308"
    print("OK  coletor: consulta à API parseada (mock)")


def teste_extrator():
    cs = extrair_contratacoes(DIARIO_FALSO, "2026-12-10")
    assert len(cs) == 3, f"esperava 3 contratações, veio {len(cs)}"
    assert sum(1 for c in cs if "dispensa" in c["modalidade"]) == 2
    assert max(c["valor"] for c in cs) == 180_000.00
    print("OK  extrator: 3 contratações, modalidades e valores corretos")
    return cs


def teste_anomalias(cs):
    a = anomalias.detectar(cs)
    frac = [x for x in a if x["tipo"] == "fracionamento"]
    assert frac and frac[0]["n_contratacoes"] == 2, "fracionamento não detectado"
    conc = [x for x in a if x["tipo"] == "concentracao"]
    assert len(conc) == 1 and conc[0]["cnpj"].startswith("55."), \
        "Beta (77% do total) deveria ser flagrada, Alpha (22%) não"
    print("OK  anomalias: fracionamento detectado, concentração só no fornecedor dominante")
    return a


def teste_alertas(a):
    texto = alertas.resumir(a, "Exemplo/SP")
    assert "PERGUNTA" in texto and "FRACIONAMENTO" in texto
    assert "R$" in texto
    vazio = alertas.resumir([], "Exemplo/SP")
    assert "nenhuma anomalia" in vazio
    print("OK  alertas: resumo com disclaimer e caso sem anomalias")


if __name__ == "__main__":
    teste_coletor()
    cs = teste_extrator()
    a = teste_anomalias(cs)
    teste_alertas(a)
    print("\nTodos os testes do radar passaram.")
