# Privacidade e LGPD — Radar Municipal

O radar trabalha com **dados públicos** (diários oficiais). Mesmo assim a LGPD
se aplica em dois pontos: os diários contêm **nomes de pessoas** (servidores
nomeados, sócios de empresas) e o bot guarda o **telefone de quem assina os
alertas**.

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
- Se um jornalista usa o radar em trabalho jornalístico, vale a exceção do
  art. 4º, II, "a" — mas a regra "pergunta, não acusação" continua valendo.

## 3. Checklist LGPD de implantação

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
| O que se coleta | Telefone dos assinantes (em código); dados públicos de diários oficiais |
| Dado sensível? | Não por regra. Diários podem conter dados pessoais de terceiros |
| Para quê | Enviar alertas; controle social de contratações públicas |
| Base legal | Consentimento (assinantes); legítimo interesse documentado (diários) |
| Onde fica | Servidor do coletivo |
| Compartilha? | Alertas são públicos por natureza; base bruta, não |
| Quanto tempo | Telefone: até a pessoa sair. Diários: [90 dias] |
| Direitos | Comandos MEUS DADOS e APAGAR; titulares de dados em diários podem pedir correção pela LAI ao município |
| Incidente | [Quem avisa, prazo, canal — preencher] |
