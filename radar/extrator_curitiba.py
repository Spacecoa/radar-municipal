"""Extração conservadora de atos do Diário Oficial Eletrônico de Curitiba.

O diário usa PDFs com sumário, edição principal e suplementos. Não há um código
único por ato como na AMP: a identidade interna combina o hash do documento QD
e a posição do ato. Apenas valores globais explícitos entram; itens nunca são
somados para formar um total presumido.
"""
import hashlib
import re

from radar.extrator import RE_CNPJ, RE_MODALIDADE, _para_float

RE_INICIO_ATO = re.compile(
    r"(?im)^[ \t]*(CONTRATOS\s*-\s*AVISO DE PUBLICAÇÃO\s+N[º°]\s*\d+|"
    r"TERMO DE ADJUDICAÇÃO/HOMOLOGAÇÃO[^\n]*)")
RE_FIM_ASSINATURA = re.compile(
    r"(?im)^[^,\n]{0,120},\s*\d{1,2}\s+de\s+[a-zç]+\s+de\s+20\d{2}\s*\.?[ \t]*$")
NUMERO = r"(\d{1,3}(?:\.\d{3})*,\d{2})"

RE_VALORES = (
    ("global", re.compile(
        r"VALOR\s+GLOBAL(?:\s+DA\s+CONTRATAÇÃO)?\s*:?\s*"
        r"(?:(?:é|será|fica)\s*)?(?:de\s*)?(?:até\s*)?(?:R\$\s*)?" + NUMERO, re.I)),
    ("do contrato", re.compile(
        r"VALOR\s+DO\s+CONTRATO\s*:?\s*(?:(?:é|será|fica)\s*)?"
        r"(?:de\s*)?(?:até\s*)?R\$\s*" + NUMERO, re.I)),
    ("total da contratação", re.compile(
        r"VALOR\s+TOTAL\s+(?:DA\s+CONTRATAÇÃO|HOMOLOGADO)\s*:?\s*"
        r"(?:de\s*)?(?:até\s*)?(?:R\$\s*)?" + NUMERO, re.I)),
    ("valor", re.compile(
        r"(?m)^[ \t]*VALOR\s*:\s*(?:R\$\s*|(?:O\s+)?valor\s+global\s+"
        r"(?:da\s+contratação)?\s*(?:é|será|fica)?\s*"
        r"(?:de\s*)?(?:até\s*)?R\$\s*)" + NUMERO, re.I)),
)

RE_EXCLUIDOS = re.compile(
    r"ERRATA|RETIFICAÇ|\bADITIVO\b|APOSTILAMENTO|RESCISÃO|\bREAJUSTE\b|"
    r"\bPRORROGAÇÃO\b|ALTERAÇÃO\s+CONTRATUAL|\bSUPRESSÃO\b|"
    r"EXTINÇÃO\s+CONTRATUAL|REGISTRO\s+DE\s+PREÇOS|EDITAL\s+DE\s+CONCURSO\s+PÚBLICO|"
    r"TERMO\s+INDENIZATÓRIO|AUTORIZA(?:ÇÃO|O)\s+(?:DE\s+)?USO|AUTORIZA\s+O\s+USO|"
    r"APOIO\s+FINANCEIRO|APOIO\s+COM\s+INFRAESTRUTURA|"
    r"TERMO\s+DE\s+FOMENTO|TERMO\s+DE\s+CONVÊNIO|OUTORGA\s+DE\s+PERMISSÃO", re.I)


def _valor(ato: str) -> tuple[float | None, str]:
    """Um único valor explícito por rótulo; divergência torna o ato ambíguo."""
    for natureza, padrao in RE_VALORES:
        valores = {_para_float(m.group(1)) for m in padrao.finditer(ato)}
        valores.discard(None)
        if len(valores) == 1:
            return valores.pop(), natureza
        if len(valores) > 1:
            return None, ""
    return None, ""


def _cnpj_valido(cnpj: str | None) -> bool | None:
    """Confere o dígito sem alterar o identificador publicado na fonte."""
    if not cnpj:
        return None
    digitos = [int(d) for d in re.sub(r"\D", "", cnpj)]
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return False
    for n in (12, 13):
        pesos = list(range(n - 7, 1, -1)) + list(range(9, 1, -1))
        resto = sum(d * p for d, p in zip(digitos[:n], pesos)) % 11
        esperado = 0 if resto < 2 else 11 - resto
        if digitos[n] != esperado:
            return False
    return True


def _nome_da_linha_cnpj(ato: str, cnpj: str | None) -> str | None:
    if not cnpj:
        return None
    pos = ato.find(cnpj)
    if pos < 0:
        return None
    linha = ato[ato.rfind("\n", 0, pos) + 1:pos]
    if "PARTES:" in linha.upper():
        return None
    linha = re.sub(r"^.*\b(?:CONTRATAD[AO]|VENCEDOR[AO]?|EMPRESA VENCEDORA)\s*:?\s*",
                   "", linha, flags=re.I)
    linha = re.sub(r"\s*(?:[–—,-]\s*)?CNPJ(?:\s+(?:n[º°.]|sob\s+n[º°.]))?\s*$",
                   "", linha, flags=re.I)
    linha = linha.strip(" \u00a0:;,-–—")
    if not linha or len(linha) > 180:
        return None
    return linha


def _fornecedor(ato: str) -> tuple[str | None, str | None]:
    # Homologações costumam nomear a adjudicatária sem o rótulo CONTRATADA.
    adjudicacao = re.search(
        r"ADJUDICO\b.{0,500}?(?:à|a)\s+empresa\s+(.+?)\s+"
        r"(?:inscrit[ao]\s+no\s+)?CNPJ(?:\s+sob\s+n[º°])?\s*[:nº°. ]*\s*(" + RE_CNPJ.pattern + ")",
        ato[:3000], re.I | re.S)
    if adjudicacao:
        nome = adjudicacao.group(1).strip(" :;,-–—\n")
        if (len(nome) <= 180 and "ABAIXO MENCIONAD" not in nome.upper()
                and not re.search(r"\bHOMOLOGO\b|\bJULGAMENTO\b", nome, re.I)):
            return nome, adjudicacao.group(2)
        return None, None
    if ato.lstrip().startswith("TERMO DE ADJUDICAÇÃO/HOMOLOGAÇÃO"):
        return None, None

    # Em homologação com mais de um vencedor, não atribuir o total a um só nome.
    marcadores = list(re.finditer(
        r"\bCONTRATAD[AO]\s*:|\bEMPRESA\s+VENCEDORA\s*:|\bVENCEDOR[AO]?\s*:",
        ato, re.I))
    trechos = [ato[m.start():m.start() + 700] for m in marcadores]
    if not trechos:
        partes = re.search(r"PARTES\s*:", ato, re.I)
        if partes:
            trechos = [ato[partes.start():partes.start() + 1600]]
    if not trechos:
        return None, None
    cnpjs = []
    for trecho in trechos:
        cnpjs.extend(RE_CNPJ.findall(trecho))
    cnpjs = list(dict.fromkeys(cnpjs))
    if len(marcadores) > 1 or len(cnpjs) > 1:
        return None, None
    cnpj = cnpjs[0] if cnpjs else None
    nome = _nome_da_linha_cnpj(ato, cnpj)
    if not nome and marcadores:
        trecho = ato[marcadores[0].end():marcadores[0].end() + 500]
        m = re.search(r"\s*([^\n]{3,180}?)(?:\s*[–—,-]?\s*CNPJ\b|\n|$)", trecho, re.I)
        nome = m.group(1).strip(" \u00a0:;,-–—") if m else None
    return nome, cnpj


def _objeto(ato: str) -> str | None:
    texto = " ".join(ato.split())
    m = re.search(r"OBJETO\s*:\s*(.+?)(?:\s+VALOR\s*:|\s+VALOR\s+GLOBAL\s*:|"
                  r"\s+DOTAÇÃO\s+ORÇAMENTÁRIA|\s+DATA\s+DA\s+ASSINATURA|"
                  r"\s+VIGÊNCIA\s*:|\s+ADJUDICO\b|\s+HOMOLOGO\b|$)", texto, re.I)
    return m.group(1).strip()[:500] if m else None


def extrair_contratacoes_curitiba(texto_diario: str, data_diario: str = "",
                                  fonte_url: str = "", edicao: str = "") -> list[dict]:
    """Extrai avisos de contrato e homologações curitibanos de alta confiança."""
    inicios = list(RE_INICIO_ATO.finditer(texto_diario))
    hash_doc = re.search(r"/([0-9a-f]{40})\.pdf", fonte_url)
    hash_doc = hash_doc.group(1) if hash_doc else hashlib.sha256(
        texto_diario.encode("utf-8")).hexdigest()
    contratacoes = []
    for i, inicio in enumerate(inicios):
        fim = inicios[i + 1].start() if i + 1 < len(inicios) else len(texto_diario)
        homologacao = inicio.group(0).lstrip().startswith("TERMO DE ADJUDICAÇÃO/HOMOLOGAÇÃO")
        limite = 3000 if homologacao else 8000
        ato = texto_diario[inicio.start():min(fim, inicio.start() + limite)]
        bloco = ato
        assinatura = RE_FIM_ASSINATURA.search(ato)
        if assinatura:
            ato = ato[:assinatura.end()]
        cabeca = ato[:3000]
        modal = RE_MODALIDADE.search(cabeca)
        if not modal or RE_EXCLUIDOS.search(cabeca):
            continue
        if homologacao:
            quebra = re.search(r"DIÁRIO OFICIAL ELETRÔNICO", cabeca)
            adjudico = re.search(r"\bADJUDICO\b", cabeca, re.I)
            # Um título de outro ato pode aparecer no miolo antes do cabeçalho
            # da página. Sem modalidade no próprio bloco, não adivinhar.
            if (quebra and adjudico and modal.start() > 150
                    and modal.start() < quebra.start() < adjudico.start()):
                continue
        # Um aviso com vários objetos mistura ajustes; não emprestar o valor de
        # um deles ao primeiro objeto. A extração unitária fica para revisão.
        if not homologacao and len(re.findall(r"\bOBJETO\s*:", ato, re.I)) != 1:
            continue
        valor, natureza = _valor(ato)
        if valor is None:
            continue
        fornecedor, cnpj = _fornecedor(ato)
        aviso = re.search(r"AVISO DE PUBLICAÇÃO\s+N[º°]\s*(\d+)", ato, re.I)
        processo = re.search(r"(?:Processo(?:\s+Administrativo)?|Protocolo|PAE)\s*"
                             r"(?:Eletrônico)?\s*(?:n[º°.])?\s*:?\s*([0-9][0-9./-]{3,30})", cabeca, re.I)
        contratacoes.append({
            "valor": valor,
            "natureza_valor": natureza,
            "modalidade": modal.group(0).lower(),
            "fornecedor": fornecedor,
            "cnpj": cnpj,
            "cnpj_valido": _cnpj_valido(cnpj),
            "objeto": _objeto(ato),
            "processo": processo.group(1) if processo else None,
            "aviso_publicacao": aviso.group(1) if aviso else None,
            "identificador_ato": f"CTBA-{hash_doc[:12]}-{inicio.start():07d}",
            "data_diario": data_diario,
            "fonte_url": fonte_url,
            "edicao": str(edicao) if edicao else None,
            "fonte_extracao": "curitiba-alta-confianca",
            "republicacao": bool(re.search(r"REPUBLICAD[AO]|REPUBLICAÇÃO", bloco, re.I)),
        })
    return contratacoes


def deduplicar_republicacoes(contratacoes: list[dict]) -> list[dict]:
    """Mantém a versão posterior apenas de republicações explícitas e coincidentes.

    Processo, CNPJ, modalidade e valor precisam ser iguais. A simples repetição
    de fornecedor ou valor não é suficiente para descartar um ato.
    """
    def chave(c):
        return (c.get("processo"), c.get("cnpj"), c.get("modalidade"), c.get("valor"))

    def publicacao(c):
        return {"data": c.get("data_diario"), "edicao": c.get("edicao"),
                "url": c.get("fonte_url"),
                "identificador_ato": c.get("identificador_ato")}

    descartados = set()
    versoes = {}
    for posterior in contratacoes:
        if not posterior.get("republicacao") or not all(chave(posterior)):
            continue
        for i, anterior in enumerate(contratacoes):
            if (anterior is not posterior and i not in descartados
                    and anterior.get("data_diario", "") < posterior.get("data_diario", "")
                    and chave(anterior) == chave(posterior)):
                descartados.add(i)
                versoes.setdefault(id(posterior), []).append(publicacao(anterior))

    resultado = []
    for i, c in enumerate(contratacoes):
        if i in descartados:
            continue
        c = dict(c)
        original_id = id(contratacoes[i])
        if original_id in versoes:
            c["publicacoes"] = sorted([publicacao(c), *versoes[original_id]],
                                      key=lambda p: p["data"] or "", reverse=True)
        resultado.append(c)
    return sorted(resultado, key=lambda c: (c.get("data_diario") or "",
                                            c.get("identificador_ato") or ""), reverse=True)
