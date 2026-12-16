"""Coletor de diários oficiais via API do Querido Diário (OKBR).

API pública: https://api.queridodiario.org.br/gazettes
Parâmetro-chave: territory_ids (código IBGE do município, 7 dígitos).
Ex.: 3550308 = São Paulo/SP. Lista de códigos: pacote `municipios` do IBGE ou
brasil.io.
"""
import os
from datetime import date, timedelta

import httpx

API_URL = os.getenv("QD_API_URL", "https://api.queridodiario.org.br")


def buscar_diarios(codigo_ibge: str, dias: int = 7, cliente=None) -> list[dict]:
    """Lista diários publicados nos últimos `dias` para um município.

    Retorna [{date, url, territory_id, edition_number, ...}].
    `cliente` injetável para testes (mock do httpx).
    """
    cliente = cliente or httpx
    params = {
        "territory_ids": codigo_ibge,
        "published_since": (date.today() - timedelta(days=dias)).isoformat(),
        "size": 100,
        "sort_by": "descending_date",
    }
    r = cliente.get(f"{API_URL}/gazettes", params=params,
                    timeout=90, follow_redirects=True)
    r.raise_for_status()
    dados = r.json()
    return dados.get("gazettes", [])


def baixar_texto(diario: dict, cliente=None) -> str:
    """Baixa o TXT extraído do diário (o Querido Diário já extrai o texto)."""
    cliente = cliente or httpx
    url = diario.get("txt_url") or diario.get("url")
    if not url:
        return ""
    r = cliente.get(url, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.text


if __name__ == "__main__":
    import sys
    codigo = sys.argv[1] if len(sys.argv) > 1 else "3550308"
    diarios = buscar_diarios(codigo)
    for d in diarios:
        print(d.get("date"), d.get("edition_number", "-"), d.get("url", "")[:80])
    print(f"\n{len(diarios)} diários encontrados.")
