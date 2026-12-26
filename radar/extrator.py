"""Extrator de contratações de diários oficiais.

Diários são texto semi-estruturado e cada município tem um formato. Estratégia:
1. Regex captura os padrões mais comuns (valor em R$, CNPJ, modalidade).
2. LLM open source (fase 2) refina os casos que o regex não cobre.

Cada contratação: {fornecedor, cnpj, valor, modalidade, objeto, data_diario}.
"""
import re

RE_VALOR = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2})", re.IGNORECASE)
RE_CNPJ = re.compile(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}")
RE_MODALIDADE = re.compile(
    r"(dispensa(?: de licitação)?|inexigibilidade|pregão(?: eletrônico| presencial)?"
    r"|tomada de preços|concorrência|adesão|carona)", re.IGNORECASE)


def _para_float(texto: str) -> float | None:
    """'1.234.567,89' -> 1234567.89"""
    try:
        return float(texto.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def extrair_contratacoes(texto_diario: str, data_diario: str = "") -> list[dict]:
    """Extrai contratações de um trecho de diário oficial.

    Heurística v1: cada bloco de ~800 caracteres contendo valor monetário +
    modalidade vira uma contratação candidata.
    """
    contratacoes = []
    for trecho in re.split(r"\n\s*\n", texto_diario):
        valores = RE_VALOR.findall(trecho)
        modal = RE_MODALIDADE.search(trecho)
        if not valores or not modal:
            continue
        valor = max((_para_float(v) for v in valores if _para_float(v)), default=None)
        if valor is None:
            continue
        cnpj = RE_CNPJ.search(trecho)
        contratacoes.append({
            "valor": valor,
            "modalidade": modal.group(0).lower(),
            "cnpj": cnpj.group(0) if cnpj else None,
            "objeto": " ".join(trecho.split())[:300],
            "data_diario": data_diario,
        })
    return contratacoes


RE_FIM_ATO_AMP = re.compile(r"Código Identificador\s*:\s*([A-Z0-9]+)", re.I)
RE_ATO_CONCLUSIVO = re.compile(r"EXTRATO|RESUMO DE CONTRATO|HOMOLOGAÇÃO|HOMOLOGAR", re.I)
RE_VALOR_GLOBAL = re.compile(
    r"valor\s+(global|do contrato|da contratação|total)\s*:?\s*(?:de\s*)?:?"
    r"\s*(?:em R\$|R\$)\s*(\d{1,3}(?:\.\d{3})*,\d{2})", re.I)


def _atos_amp(texto: str):
    """Separa atos pelo código oficial de publicação, sem misturar documentos."""
    inicio = 0
    for m in RE_FIM_ATO_AMP.finditer(texto):
        yield texto[inicio:m.end()], m.group(1)
        inicio = m.end()


def _valor_conclusivo(ato: str) -> tuple[float | None, str]:
    """Só aceita valor explícito; nunca escolhe o maior número do ato.

    Vários valores globais diferentes tornam o ato ambíguo e são rejeitados.
    Homologações com vários vencedores usam apenas o TOTAL consolidado, quando
    publicado; sem esse total, não se soma nem se escolhe um vencedor ao acaso.
    """
    achados = [(m.start(), m.group(1).lower(), _para_float(m.group(2)))
               for m in RE_VALOR_GLOBAL.finditer(ato)]
    if not achados:
        return None, ""
    # O valor global/do contrato prevalece sobre os totais de cada item.
    for rotulo in ("global", "do contrato", "da contratação"):
        valores = {a[2] for a in achados if a[1] == rotulo}
        if len(valores) == 1:
            return valores.pop(), rotulo
        if len(valores) > 1:
            return None, ""
    totais = [a for a in achados if a[1] == "total"]
    # Sem valor global, homologação com vencedores usa o TOTAL consolidado final.
    if len(achados) > 1 and totais:
        ultimo = totais[-1]
        if "VENCEDOR" in ato.upper() and ultimo[0] == max(a[0] for a in achados):
            return ultimo[2], "total consolidado"
    valores = {a[2] for a in totais}
    if len(valores) == 1:
        return valores.pop(), "total"
    return None, ""


# Rótulos que delimitam o nome da contratada quando vazam para a captura.
_ROTULOS_VAZADOS = re.compile(
    r"[-–.,\s]*(?:CNPJ\b|OBJETO\s*:|VALOR\b|EMPRESA\b|LOTE\b|VIG[ÊE]NCIA\b|PRAZO\b)"
    r"|\s+\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", re.I)
_SUFIXO_SOCIETARIO = re.compile(
    r"\b(?:LTDA|S\.?\s?A\.?|EIRELI|MEI?\b|EPP|S/?C)\b\.?", re.I)


def _limpa_nome(nome: str) -> str | None:
    """Corta do nome da contratada o que é campo seguinte, não nome.

    Casos reais (dez/2026): "NORDICA VEICULOS S.A.CNPJ. 77.9..." (CNPJ colado),
    "COMERCIAL VANGUARDEIRA EIRELI,CNPJ. ...", "A PAGINA ... LTDA– 01.795..."
    (número de CNPJ sem o rótulo) e texto cirílico corrompido da fonte após
    "LTDA - ". O sufixo societário só corta quando o resto não parece nome.
    """
    corte = _ROTULOS_VAZADOS.search(nome)
    if corte:
        nome = nome[:corte.start()]
    suf = _SUFIXO_SOCIETARIO.search(nome)
    if suf:
        resto = nome[suf.end():].strip(" .,:;-–")
        if re.search(r"\d|:|CNPJ|OBJETO|VALOR|EMPRESA|LOTE|PRAZO", resto, re.I):
            nome = nome[:suf.end()]
    return nome.strip(" :;,-–")[:200] or None


def _campo_contratada(ato: str) -> tuple[str | None, str | None]:
    """Busca fornecedor/CNPJ só depois de marcador da contratada/vencedora."""
    marcador = None
    for padrao in (r"\bCONTRATAD[AO]\b", r"\bEMPRESA VENCEDORA\b", r"\bVENCEDOR\b",
                   r"\bFORNECEDOR\b"):
        marcador = re.search(padrao, ato, re.I)
        if marcador:
            break
    if not marcador:
        return None, None
    trecho = ato[marcador.start():marcador.start() + 1800]
    cnpj = RE_CNPJ.search(trecho)
    nome = re.search(r"Razão social\s*:\s*(.+?)(?:\s+CNPJ\s*:|\s+Endereço\s*:|$)",
                     trecho, re.I)
    if not nome:
        # Sem CNPJ após o nome, o fallback anterior capturava até o fim do
        # trecho e engolia o OBJETO. Para no próximo rótulo de campo.
        nome = re.search(r"(?:Licitante\s+)?Contratad[ao]\s*:\s*(.+?)"
                         r"(?:\s+-?\s*CNPJ\b|\s+OBJETO\s*:|\s+VALOR\b|"
                         r"\s+CONTRATANTE\b|\s+VIG[ÊE]NCIA\b|$)", trecho, re.I)
    if not nome and "VENCEDOR" in marcador.group(0).upper():
        nome = re.search(r"VENCEDOR[AO]?\s*:\s*(.+?)(?:\s+com\s+(?:os|as)\b|"
                         r"\s+para\s+o\s+item\b|\s+no\s+valor\s+total|\s+CNPJ\b|$)", trecho, re.I)
    return (_limpa_nome(nome.group(1)) if nome else None,
            cnpj.group(0) if cnpj else None)


def _objeto_ato(ato: str) -> str | None:
    m = re.search(r"Objeto\s*:\s*(.+?)(?:\s+Itens\s*/|\s+Valor\s+|"
                  r"\s+\d+\.\s*VALOR|\s+Vigência\s*:|\s+Prazo\s+de|$)", ato, re.I)
    if not m:
        m = re.search(r"cujo objeto\s+(?:(?:é|trata-se)\s+(?:da|de|a|o)?\s*)?(.+?)"
                      r"\.\s+(?:EMPRESAS?\s+VENCEDORAS?|VENCEDOR)", ato, re.I)
    return m.group(1).strip()[:300] if m else None


def extrair_contratacoes_amp(texto_diario: str, data_diario: str = "",
                             fonte_url: str = "", edicao: str = "") -> list[dict]:
    """Extrai somente atos conclusivos e valores explícitos das edições AMP.

    Conservador por desenho: editais, erratas, aditivos e blocos ambíguos ficam
    fora. Cada item mantém código do ato, edição e URL para auditoria.
    """
    contratacoes = []
    for bruto, identificador in _atos_amp(texto_diario):
        ato = " ".join(bruto.split())
        cabeca = ato[:500].upper()
        if not RE_ATO_CONCLUSIVO.search(ato) or not RE_MODALIDADE.search(ato):
            continue
        if any(x in cabeca for x in ("ERRATA", "RETIFICAÇÃO", "TERMO ADITIVO",
                                     "AUTORIZAÇÃO DE DISPENSA", "EXTRATO DA JUSTIFICATIVA")):
            continue
        # Aditivos/apostilamentos podem repetir o valor do contrato original.
        # Atas de registro de preços indicam teto potencial, não gasto realizado.
        if re.search(r"EXTRATO DE (?:ADITIVO|APOSTILAMENTO)|"
                     r"(?:ADITIVO|APOSTILAMENTO)\s+\d+\s+AO\s+CONTRATO", ato, re.I):
            continue
        if "ATA DE REGISTRO DE PREÇOS" in cabeca and "EXTRATO DE ADESÃO" not in cabeca:
            continue
        valor, natureza = _valor_conclusivo(ato)
        if valor is None:
            continue
        modal = RE_MODALIDADE.search(ato)
        fornecedor, cnpj = _campo_contratada(ato)
        varias_contratadas = len(re.findall(r"\bCONTRATAD[AO]\s*:", ato, re.I)) > 1
        if natureza == "total consolidado" or varias_contratadas:
            # Total de vários fornecedores nunca é atribuído ao primeiro nome.
            fornecedor, cnpj = None, None
        processo = re.search(r"Processo(?: Administrativo)?\s*(?:nº|n°|n\.)?\s*"
                             r":?\s*([0-9][0-9./-]{3,30})", ato, re.I)
        contratacoes.append({
            "valor": valor,
            "natureza_valor": natureza,
            "modalidade": modal.group(0).lower(),
            "fornecedor": fornecedor,
            "cnpj": cnpj,
            "objeto": _objeto_ato(ato),
            "processo": processo.group(1) if processo else None,
            "identificador_ato": identificador,
            "data_diario": data_diario,
            "fonte_url": fonte_url,
            "edicao": str(edicao) if edicao else None,
            "fonte_extracao": "amp-alta-confianca",
        })
    return contratacoes

