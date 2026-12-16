"""Testes do agendador e da cadeia de fallback de fontes.

Uso: python tests/test_agendador.py
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar.agendador import pendentes, rodar, carregar_estado
from radar.fontes import coletar

MUNS = {"4106902": "Curitiba", "4109401": "Guarapuava", "4113700": "Londrina"}


class FonteOk:
    nome = "fonte-ok"
    def buscar(self, codigo, dias):
        return [{"data": "2026-12-17", "url": "http://x/1.pdf",
                 "municipio_ibge": codigo, "fonte": self.nome}]

class FonteQuebrada:
    nome = "fonte-quebrada"
    def buscar(self, codigo, dias):
        raise TimeoutError("fora do ar")

class FonteVazia:
    nome = "fonte-vazia"
    def buscar(self, codigo, dias):
        return []


def teste_fallback_cadeia():
    # quebrada -> vazia -> ok: deve chegar na terceira e registrar as falhas
    diarios, falhas = coletar("4106902", fontes=[FonteQuebrada(), FonteVazia(), FonteOk()])
    assert len(diarios) == 1 and diarios[0]["fonte"] == "fonte-ok"
    assert falhas == ["fonte-quebrada:TimeoutError", "fonte-vazia:vazio"]
    print("OK  fontes: fallback quebrada->vazia->ok com falhas registradas")


def teste_todas_falham():
    diarios, falhas = coletar("4106902", fontes=[FonteQuebrada()])
    assert diarios == [] and falhas
    print("OK  fontes: todas falhando retorna vazio, nunca inventa dado")


def teste_pendentes():
    estado = {"4106902": {"ultima_coleta": date.today().isoformat()}}
    falta = pendentes(estado, MUNS)
    assert "4106902" not in falta and len(falta) == 2
    print("OK  agendador: só coleta quem está devendo")


def teste_rodar_e_estado(tmp="/tmp/teste_radar_estado.json"):
    def coletar_falso(codigo, dias):
        return ([{"data": "2026-12-17"}], []) if codigo != "4113700" else ([], ["qd:TimeoutError"])
    resumo = rodar(MUNS, forcar=True, coletar_fn=coletar_falso, caminho=Path(tmp))
    assert resumo["4106902"]["status"] == "ok"
    assert resumo["4113700"]["status"] == "falha"  # falha não interrompe os demais
    estado = carregar_estado(Path(tmp))
    assert estado["4109401"]["ultima_coleta"] == date.today().isoformat()
    assert estado["4113700"]["ultima_coleta"] is None
    print("OK  agendador: rodada com falha parcial, estado persistido")


if __name__ == "__main__":
    teste_fallback_cadeia()
    teste_todas_falham()
    teste_pendentes()
    teste_rodar_e_estado()
    print("\nTodos os testes do agendador passaram.")
