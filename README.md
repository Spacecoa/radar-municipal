# Radar Municipal

![Licença: AGPL-3.0](https://img.shields.io/badge/licen%C3%A7a-AGPL--3.0-blue)
![Python](https://img.shields.io/badge/python-3.11%2B-green)

> **Radar Municipal** — motor de dados do painel web independente
> [radar-municipal-site](https://github.com/Spacecoa/radar-municipal-site). Nasceu no COLOSSO e hoje tem desenvolvimento próprio.

**O que é:** um vigia das contratações da prefeitura. Ele lê o diário oficial do
município, procura padrões que merecem explicação (ex.: a mesma empresa ganhando
vários contratos logo abaixo do valor que exigiria licitação) e alimenta um
painel web em linguagem simples. Alertas por WhatsApp são opcionais.

**Regra de ouro:** um alerta é uma PERGUNTA, não uma acusação. O radar mostra
dados públicos e sugere a pergunta que qualquer cidadão pode fazer à prefeitura
pela Lei de Acesso à Informação. Alertas citam empresa e CNPJ, nunca nome de
pessoa física — detalhes de privacidade em [docs/PRIVACIDADE.md](docs/PRIVACIDADE.md).

**Para quem é:** coletivos, observatórios, jornalistas locais, conselhos
municipais. Código aberto (AGPL-3.0).

## O que você precisa

- Python 3.11 ou superior
- (Opcional) Um servidor com Ollama para a extração por IA; sem ele, o radar
  funciona com a extração simples
- (Opcional) Evolution API para os alertas no WhatsApp

## Como colocar para funcionar

```bash
# 1. Baixar e instalar
git clone https://github.com/Spacecoa/radar-municipal.git
cd radar-municipal
pip install -r requirements.txt

# 2. Testar (não precisa de internet nem de serviços)
python tests/test_radar.py

# 3. Ver os diários de um município (ex.: Curitiba)
python -m radar.coletor 4106902

# 4. Rodar a coleta diária dos 15 municípios do Paraná
python -m radar.agendador

# 5. Agendar todo dia às 6h (cron)
0 6 * * * cd /caminho/radar-municipal && python -m radar.agendador
```

## Como receber os alertas (depois de instalado)

- Mande qualquer mensagem para o número do robô → ele se apresenta e assina
  seus alertas
- Todo alerta termina com a **pergunta pronta** para enviar à prefeitura pela LAI
- **MEUS DADOS** mostra o que é guardado · **APAGAR** cancela e apaga tudo

## De onde vêm os dados

1. **Querido Diário** (Open Knowledge Brasil) — fonte principal, gratuita
2. **Diário Oficial dos Municípios do Estado do Paraná** (AMP, sistema SIGPub) —
   alternativa estadual, endpoint validado em produção (dez/2026): uma edição
   diária reúne os atos dos municípios associados; o radar baixa o PDF e recorta
   a seção do município. Cobre municípios pequenos que o Querido Diário ainda
   não tem (no piloto: Colombo, Paranaguá e Umuarama — ampliação gradual).
   Na AMP, a extração de alta confiança separa os atos pelo `Código Identificador`
   e aceita somente extratos, resumos de contrato e homologações com valor
   explícito. Editais, autorizações, justificativas, erratas, aditivos,
   apostilamentos e atas de registro de preços ficam fora do total contratado.
3. **Portal da prefeitura** — último recurso

Se todas falharem, o município fica marcado como "falha" para revisão.
O radar **nunca inventa dado**.

## Pipeline

A coleta diária (`python -m radar.agendador`) roda o pipeline completo:
diários → extração (regex + IA opcional) → detecção de anomalias sobre o
histórico → texto de alerta. Contratações ficam em `dados/contratacoes-*.jsonl`
(sem duplicar) e alertas já enviados não repetem — o cron é idempotente.

## Atenção aos valores legais

Os limites de dispensa de licitação (Lei 14.133/2021) mudam todo ano por decreto.
Estão em `radar/anomalias.py` — atualize todo mês de janeiro. Vigentes em 2026:
obras R$ 130.984,20 | compras e serviços R$ 65.492,11.

Projeto independente, originado no ecossistema COLOSSO. Núcleo compartilhado: github.com/Spacecoa/colosso-core
Painel web: github.com/Spacecoa/radar-municipal-site
