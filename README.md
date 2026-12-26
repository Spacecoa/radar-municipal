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
municipais e entidades de governança. Código aberto (AGPL-3.0), com dados
públicos rastreáveis e minimização de dados pessoais.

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

## Recorte anual verificado de Curitiba

O piloto de Curitiba (IBGE `4106902`) cobre **18/12/2025 a 17/12/2026**, período
inclusivo de 365 dias. Foram verificados **538 documentos** do Querido Diário:
**226 edições principais e 312 suplementos**. Principais e suplementos podem
compartilhar o número da edição; a classificação usa o cabeçalho interno porque
o campo de edição extra do agregador não se mostrou confiável nesse recorte.

O resultado contém **75 atos conclusivos**, depois de deduplicar **1 republicação
explícita**, totalizando **R$ 238.819.295,38**. São valores de **atos publicados,
não pagamentos executados**, e o total não representa todo o gasto municipal.
A edição de 18/12/2026 não estava indexada na fonte e não foi estimada. O
[portal oficial de Curitiba](https://legisladocexterno.curitiba.pr.gov.br/DiarioConsultaExterna_Pesquisa.aspx)
permanece disponível para conferência complementar.

O extrator específico aceita aviso de contrato com um único objeto e homologação
com valor global e modalidade confiáveis. Não soma itens nem transforma aditivos,
reajustes, prorrogações, alterações contratuais, autorizações, justificativas,
atas ou registros de preços e blocos ambíguos em nova contratação. Fornecedor ou
CNPJ ausente permanece não identificado. Republicações só são deduplicadas quando
o documento posterior as declara e processo, CNPJ, modalidade e valor coincidem;
todas as publicações continuam rastreadas.

Um CNPJ publicado com dígito verificador inconsistente foi preservado como na
fonte e marcado com `cnpj_valido: false`. Não é corrigido por suposição nem
removido silenciosamente; a conferência deve ser feita no documento oficial.

Para reproduzir o recorte a partir dos textos e metadados já baixados:

```bash
python tools/processar_curitiba_anual.py \
  --cache /caminho/cache-qd/4106902 \
  --saida /caminho/dados-piloto-confiavel
```

O processador confere quantidade, período e SHA-256 dos textos antes de gerar
`contratacoes-4106902.jsonl` e `cobertura-4106902.json`, com método, integridade,
fontes e limitações. Os identificadores `CTBA-*` são técnicos, não códigos
oficiais dos atos.

## Recorte anual verificado da AMP (Colombo, Paranaguá e Umuarama)

O recorte de **18/12/2025 a 17/12/2026** (mesma janela de 365 dias de Curitiba)
cobre **251 edições** da AMP, baixadas uma única vez para os três municípios —
não há dia faltante na janela; 114 dias sem edição são fins de semana e
feriados. Resultado, após deduplicação de republicações pelo par
(Código Identificador, valor):

- **Colombo:** 111 atos conclusivos, R$ 183.295.980,97 — seção própria em
  241 das 251 edições;
- **Paranaguá:** 43 atos, R$ 8.638.222,61 — seção em 242 edições;
- **Umuarama:** 20 atos, R$ 3.590.783,27 — seção em 193 edições.

Verificações: a sobreposição 06/11–17/12/2026 reproduz exatamente os atos do
recorte anterior já validado (edição de 18/12/2026 fica de fora por estar fora
da janela), o SHA-256 de cada PDF é conferido na leitura e amostras aleatórias
de atos foram checadas contra o texto-fonte. Para reproduzir:

```bash
python tools/baixar_amp_anual.py --inicio 2025-12-18 --fim 2026-12-17 \
  --cache dados/cache-amp
python tools/processar_amp_anual.py --cache dados/cache-amp \
  --saida dados --inicio 2025-12-18 --fim 2026-12-17
```

O downloader grava com verificação pós-escrita (relê e confere o hash), é
resumível e marca dias sem edição para não reconsultá-los. PDFs e textos ficam
no cache local (fora do git).

## Emendas parlamentares federais (CGU)

Complemento vindo do projeto irmão
[emendas-rastreaveis](https://github.com/Spacecoa/emendas-rastreaveis): as
emendas federais com destino aos municípios do piloto, do arquivo único de
dados abertos da CGU (Portal da Transparência). O processador filtra **somente
pela coluna Código Município IBGE** — localidade de texto livre sem código
nunca é atribuída por suposição — e grava `emendas-<ibge>.jsonl` +
`emendas-cobertura.json` (fonte, data, SHA-256 do arquivo, método e
limitações). População do Censo 2022 (IBGE, SIDRA 9514) acompanha a cobertura
para o indicador de pagamento por habitante.

```bash
curl -fL -o /tmp/EmendasParlamentares.zip \
  https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/emendas-parlamentares/EmendasParlamentares.zip
unzip -p /tmp/EmendasParlamentares.zip EmendasParlamentares.csv > /tmp/EmendasParlamentares.csv
python tools/processar_emendas_cgu.py --csv /tmp/EmendasParlamentares.csv --saida dados
```

Recorte de 26/12/2026 (95.239 linhas no arquivo): Curitiba 83 emendas,
Umuarama 33, Colombo 11, Paranaguá 5. **Execução financeira não comprova a
entrega física do objeto** — o painel trata cada emenda como pergunta, nunca
como conclusão. Dotação e autorizado aguardam integração SIOP.

## Pipeline

A coleta diária (`python -m radar.agendador`) roda o pipeline completo:
diários → extração (regex + IA opcional) → detecção de anomalias sobre o
histórico → texto de alerta. Contratações ficam em `dados/contratacoes-*.jsonl`
(sem duplicar) e alertas já enviados não repetem — o cron é idempotente.

## Testes de regressão

Os 32 testes usam amostras locais, sem rede nem serviços externos:

```bash
PYTHONPATH=/caminho/colosso-core:. bash -c \
  'for t in tests/test_radar.py tests/test_extrator_pr.py tests/test_pipeline.py tests/test_agendador.py tests/test_curitiba.py; do python "$t" || exit 1; done'
```

Cobrem extração, valores globais, exclusões, CNPJ (inclusive o caso-limite de
resto zero), deduplicação, fontes, paginação, pipeline e agendamento.

## Atenção aos valores legais

Os limites de dispensa de licitação (Lei 14.133/2021) mudam todo ano por decreto.
Estão em `radar/anomalias.py` — atualize todo mês de janeiro. Vigentes em 2026:
obras R$ 130.984,20 | compras e serviços R$ 65.492,11.

Projeto independente, originado no ecossistema COLOSSO. Núcleo compartilhado: github.com/Spacecoa/colosso-core
Painel web: github.com/Spacecoa/radar-municipal-site
