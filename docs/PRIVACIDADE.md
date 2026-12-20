# Privacidade e LGPD — Radar Municipal

O radar trabalha com **dados públicos** (diários oficiais). Mesmo assim a LGPD
se aplica porque os documentos podem conter **nomes de pessoas**. O site
estático não tem assinantes nem coleta telefone; o bot opcional de alertas,
quando implantado, guarda somente o identificador protegido do telefone de
quem consente em assinar.

## 1. Aviso de privacidade — pronto para colar no bot

> Eu sou o Radar Municipal, mantido por [NOME DO COLETIVO]. Eu leio o diário
> oficial da sua cidade, que é público, e envio alertas sobre contratações que
> merecem uma pergunta à prefeitura. Um alerta é uma PERGUNTA, nunca uma
> acusação. Guardo só o código do seu telefone para te mandar os alertas.
> Responda MEUS DADOS para ver o que eu guardo, ou APAGAR para parar de
> receber e apagar tudo. Dúvidas: [E-MAIL DO COLETIVO].

## 2. Como tratamos os dados (consentimento e base legal)

- **Assinantes dos alertas**: a pessoa se inscreve espontaneamente
  (consentimento, art. 7º, I). Sair é fácil: **APAGAR**.
- **Dados dos diários oficiais**: publicados pelo poder público; o radar os
  retrata por **legítimo interesse** (art. 7º, IX) — controle social do gasto
  público. Esse balanço está documentado neste arquivo.
- **Regra de proteção**: alertas citam **empresa e CNPJ**, nunca o nome de
  sócio pessoa física. Anomalia vira pergunta, não acusação — isso protege
  as pessoas e protege quem opera o radar.
- **Minimização no painel**: os registros estruturados guardam somente os campos
  necessários à fiscalização — ato, data, edição, processo, modalidade, objeto,
  valor, organização fornecedora/CNPJ quando identificados e links da fonte.
  Não extraímos signatários, sócios, CPF, e-mail ou telefone dos diários. Na
  auditoria do recorte anual de Curitiba, esses três últimos tipos não aparecem
  nos campos estruturados.
- **Acesso à fonte**: o painel aponta para os documentos oficiais sem republicar
  seus textos integrais nem criar perfis de pessoas. Divergências são sinalizadas
  e corrigidas pela fonte, nunca por suposição ou exclusão silenciosa.
- **Site e bot são separados**: o site estático não possui cadastro, assinatura,
  cookies de rastreamento ou base de titulares. Consentimento, HMAC e os comandos
  abaixo dizem respeito apenas ao bot opcional.
- Se um jornalista usa o radar em trabalho jornalístico, vale a exceção do
  art. 4º, II, "a" — mas a regra "pergunta, não acusação" continua valendo.

## 3. Checklist LGPD de implantação

- [ ] Site estático sem cadastro, rastreadores ou dados brutos de diários
- [ ] Registros estruturados sem CPF, e-mail, telefone ou nomes de signatários
- [ ] Alertas sempre por empresa/CNPJ — revisar qualquer regra nova que cite pessoas
- [ ] Telefone dos assinantes em HMAC (`AUDIT_HMAC_KEY` longa e secreta)
- [ ] Textos de diários guardados têm prazo de descarte (sugestão: 90 dias;
      o alerta já guarda o resumo necessário)
- [ ] Aviso de privacidade na mensagem de boas-vindas
- [ ] E-mail do encarregado divulgado
- [ ] Conferência humana antes de publicar alerta em canal aberto
- [ ] Plano de incidente: quem avisa a ANPD se a base vazar

## 4. ROPA — registro das operações (uma página)

| Campo | Resposta |
|---|---|
| Quem responde (controlador) | [Nome do coletivo/observatório] |
| Contato do encarregado | [e-mail] |
| O que se coleta | Site: nenhum dado de visitante. Bot opcional: telefone do assinante em HMAC. Motor: campos públicos mínimos de contratações e organizações |
| Dado sensível? | Não por regra. Diários podem conter dados pessoais de terceiros, não reproduzidos nos campos estruturados |
| Para quê | Enviar alertas; controle social de contratações públicas |
| Base legal | Site: não coleta dados pessoais de visitantes. Bot: consentimento. Motor: legítimo interesse documentado para controle social |
| Onde fica | Servidor do coletivo |
| Compartilha? | Alertas são públicos por natureza; base bruta, não |
| Quanto tempo | Telefone: até a pessoa sair. Diários: [90 dias] |
| Direitos | Comandos MEUS DADOS e APAGAR; titulares de dados em diários podem pedir correção pela LAI ao município |
| Incidente | [Quem avisa, prazo, canal — preencher] |
