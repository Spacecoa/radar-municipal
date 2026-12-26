"""Fontes de diários oficiais: cadeia de fallback plugável.

Ordem de tentativa por município:
1. Querido Diário (API nacional da OKBR) — cobertura ampla, texto já extraído
2. Agregador estadual do PR (Diário Oficial dos Municípios / associações)
3. Portal do próprio município (URL registrada manualmente)

Cada fonte implementa `buscar(codigo_ibge, dias) -> list[diario]` e
`baixar_texto(diario) -> str`. Diário: {data, url, municipio_ibge, fonte}.
Se todas falharem: o município entra na fila de falhas para revisão —
nunca inventar dados.
"""
import re
from datetime import date, timedelta

import httpx

from radar import coletor


class FonteQueridoDiario:
    nome = "querido-diario"

    def buscar(self, codigo_ibge: str, dias: int) -> list[dict]:
        diarios = coletor.buscar_diarios(codigo_ibge, dias)
        return [{"data": d.get("date"), "url": d.get("url"),
                 "txt_url": d.get("txt_url"),
                 "numero_edicao": d.get("edition") or d.get("edition_number"),
                 "municipio_ibge": codigo_ibge, "fonte": self.nome}
                for d in diarios]

    def baixar_texto(self, diario: dict) -> str:
        return coletor.baixar_texto(diario)


class FonteAgregadorPR:
    """Diário Oficial dos Municípios do Estado do Paraná (AMP, sistema SIGPub).

    VALIDADO em produção em 2026-12-20: a AMP publica UMA edição diária com os
    atos de todos os municípios associados. Fluxo real do site (Symfony):
    1. GET {URL_BASE}/  → cookie de sessão + token CSRF do form `calendar`
    2. POST {URL_BASE}/materia/calendario  (X-Requested-With: XMLHttpRequest)
       dados: calendar[day], calendar[month], calendar[year], calendar[_token]
       resposta: {"edicao": [{"link_diario": ..., "numero_edicao": ...}],
                  "url_arquivos": "https://www-storage.voxtecnologia.com.br/..."}
    3. PDF da edição: url_arquivos + link_diario + ".pdf"

    A edição é única para todos os municípios — a fatia de cada município é
    extraída do texto em `baixar_texto`. Cobre municípios pequenos que o
    Querido Diário ainda não tem; capitais usam portal próprio.
    """
    nome = "agregador-pr"
    URL_BASE = "https://www.diariomunicipal.com.br/amp"
    UA = "Mozilla/5.0 (compatible; radar-municipal/0.2; +transparencia)"

    # Municípios do piloto que publicam na AMP — id da entidade no SIGPub.
    # Confirmados na listagem pública do sistema em 2026-12-20. Ampliar no piloto.
    ENTIDADES = {
        "4105805": {"entidade": "8887", "nome": "Colombo"},
        "4118204": {"entidade": "16026", "nome": "Paranaguá"},
        "4128104": {"entidade": "14275", "nome": "Umuarama"},
    }

    def _edicao_do_dia(self, data: date, cliente) -> dict | None:
        """Consulta a edição de um dia. None se não houve edição (fds/feriado)."""
        home = cliente.get(f"{self.URL_BASE}/", timeout=60, follow_redirects=True)
        home.raise_for_status()
        m = re.search(r'name="calendar\[_token\]"[^>]*value="([^"]+)"', home.text)
        if not m:
            raise ValueError("token CSRF não encontrado na página da AMP")
        r = cliente.post(f"{self.URL_BASE}/materia/calendario",
                         headers={"X-Requested-With": "XMLHttpRequest"},
                         data={"calendar[day]": str(data.day),
                               "calendar[month]": str(data.month),
                               "calendar[year]": str(data.year),
                               "calendar[_token]": m.group(1)},
                         timeout=60)
        r.raise_for_status()
        dados = r.json()
        edicoes = dados.get("edicao") or []
        if not edicoes:
            return None
        ed = edicoes[0]
        return {"data": dados.get("data_controle"),
                "url": f"{dados['url_arquivos']}{ed['link_diario']}.pdf",
                "numero_edicao": ed.get("numero_edicao")}

    def buscar(self, codigo_ibge: str, dias: int, cliente=None) -> list[dict]:
        if codigo_ibge not in self.ENTIDADES:
            raise NotImplementedError(f"{codigo_ibge} não publica na AMP")
        fechar = cliente is None
        cliente = cliente or httpx.Client(headers={"User-Agent": self.UA})
        diarios = []
        try:
            for d in range(dias):
                data = date.today() - timedelta(days=d)
                ed = self._edicao_do_dia(data, cliente)
                if ed:
                    ed.update({"municipio_ibge": codigo_ibge,
                               "municipio_nome": self.ENTIDADES[codigo_ibge]["nome"],
                               "fonte": self.nome})
                    diarios.append(ed)
        finally:
            if fechar:
                cliente.close()
        return diarios

    def baixar_texto(self, diario: dict, cliente=None) -> str:
        """Baixa o PDF da edição e extrai o texto do município (pypdf)."""
        r = (cliente or httpx).get(diario["url"], timeout=120,
                                   follow_redirects=True)
        r.raise_for_status()
        from pypdf import PdfReader
        import io
        leitor = PdfReader(io.BytesIO(r.content))
        texto = "\n".join(p.extract_text() or "" for p in leitor.pages)
        return fatia_municipio(texto, diario.get("municipio_nome", ""))


RE_CABECALHO_MUNICIPIO = re.compile(
    r"(PREFEITURA MUNICIPAL DE|CÂMARA MUNICIPAL DE|CÂMARA MUNICIPAL DO"
    r"|MUNICÍPIO DE|MUNICÍPIO DA|MUNICIPIO DE)"
    r"\s+([A-ZÀ-Ú][A-ZÀ-Ú\s\-]{1,40})")


def fatia_municipio(texto: str, municipio: str) -> str:
    """Recorta as seções do município na edição única da AMP.

    Âncora SOMENTE em cabeçalhos oficiais (ex.: PREFEITURA MUNICIPAL DE X,
    CÂMARA MUNICIPAL DE X) — nunca em menções ao nome no meio do texto,
    que pertenceriam ao ato de OUTRO município. Um município pode ter
    várias seções (prefeitura + câmara): todas entram.
    Se nenhum cabeçalho do município existir, retorna "" (nunca inventar).
    """
    if not municipio:
        return texto
    alvo = municipio.upper()
    cabecalhos = list(RE_CABECALHO_MUNICIPIO.finditer(texto))
    partes = []
    for i, m in enumerate(cabecalhos):
        nome = m.group(2).strip()
        if not nome.startswith(alvo):
            continue
        fim = cabecalhos[i + 1].start() if i + 1 < len(cabecalhos) else len(texto)
        partes.append(texto[m.start():fim])
    return "\n".join(partes)


class FontePortalMunicipal:
    """Último recurso: página de diário do próprio município (URL manual)."""
    nome = "portal-municipal"

    def __init__(self, urls: dict[str, str] | None = None):
        self.urls = urls or {}  # {codigo_ibge: url_da_pagina_de_diarios}

    def buscar(self, codigo_ibge: str, dias: int) -> list[dict]:
        if codigo_ibge not in self.urls:
            raise NotImplementedError(f"sem URL registrada para {codigo_ibge}")
        # TODO(produção): parsear a página e listar edições recentes
        raise NotImplementedError("parser do portal a implementar por município")

    def baixar_texto(self, diario: dict) -> str:
        r = httpx.get(diario["url"], timeout=120, follow_redirects=True)
        r.raise_for_status()
        return r.text


def cadeia_padrao() -> list:
    return [FonteQueridoDiario(), FonteAgregadorPR(), FontePortalMunicipal()]


def coletar(codigo_ibge: str, dias: int = 1, fontes=None) -> tuple[list[dict], list[str]]:
    """Tenta as fontes em ordem. Retorna (diarios, falhas).

    falhas: nomes das fontes que falharam (para monitoramento).
    """
    fontes = fontes or cadeia_padrao()
    falhas = []
    for fonte in fontes:
        try:
            diarios = fonte.buscar(codigo_ibge, dias)
            if diarios:
                return diarios, falhas
            falhas.append(f"{fonte.nome}:vazio")
        except Exception as e:
            falhas.append(f"{fonte.nome}:{type(e).__name__}")
    return [], falhas
