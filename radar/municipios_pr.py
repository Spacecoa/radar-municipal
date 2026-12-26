"""Municípios do Paraná para o piloto do radar (códigos IBGE, 7 dígitos).

Amostra curada: capital + principais polos regionais, cobrindo todas as
mesorregiões do estado. Fonte dos códigos: IBGE.
"""

MUNICIPIOS_PR = {
    "4106902": "Curitiba",
    "4105805": "Colombo",
    "4125506": "São José dos Pinhais",
    "4101804": "Araucária",
    "4104204": "Campo Largo",          # Região Metropolitana de Curitiba
    "4113700": "Londrina",             # Norte
    "4115200": "Maringá",              # Noroeste
    "4128104": "Umuarama",             # Noroeste
    "4101408": "Apucarana",            # Norte Central
    "4119905": "Ponta Grossa",         # Campos Gerais
    "4109401": "Guarapuava",           # Centro-Sul
    "4104808": "Cascavel",             # Oeste
    "4127700": "Toledo",               # Oeste
    "4108304": "Foz do Iguaçu",        # Oeste fronteira
    "4118204": "Paranaguá",            # Litoral
}

# Todos os municípios do PR têm código IBGE começando com "41".
PREFIXO_UF_PR = "41"


def listar() -> dict[str, str]:
    """Retorna {codigo_ibge: nome} da amostra do piloto."""
    return dict(MUNICIPIOS_PR)
