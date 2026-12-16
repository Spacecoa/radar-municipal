# Radar Municipal

Fiscalização cidadã de gastos públicos municipais: lê diários oficiais (via API do
Querido Diário/OKBR), extrai licitações e contratações, detecta anomalias e envia
alertas em linguagem simples pelo WhatsApp. Eixo 2 do projeto COLOSSO.

## Princípios

- Dados públicos como bem comum; código AGPL-3.0
- Construir sobre o Querido Diário (OKBR), nunca raspar portais do zero
- Alerta em linguagem simples: dado só vira fiscalização quando alguém entende
- Toda anomalia é uma PERGUNTA, não uma acusação — o cidadão cobra explicação

## Componentes

| Módulo | Função |
|---|---|
| `radar/coletor.py` | Busca e baixa diários oficiais por município (código IBGE) |
| `radar/extrator.py` | Extrai contratações estruturadas (fornecedor, valor, modalidade, objeto) |
| `radar/anomalias.py` | Regras de detecção: fracionamento, preço fora da curva, concentração, pico eleitoral |
| `radar/alertas.py` | Resumo em linguagem simples + envio WhatsApp (Evolution API) |

## Rodar

```bash
pip install -r requirements.txt
python -m radar.coletor 3550308 --dias 7     # diários de São Paulo/SP da última semana
python tests/test_radar.py                    # testes com API mockada
```

## Verificação de fatos

Anomalia detectada por regra NÃO é prova de irregularidade. O alerta sempre inclui
os dados brutos (edição, data, valores) e a pergunta que o cidadão pode fazer à
prefeitura via Lei de Acesso à Informação.
