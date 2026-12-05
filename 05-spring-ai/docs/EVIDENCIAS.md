# Evidências de homologação — FinVoice AI

[Voltar ao projeto](../README.md) · [Guia de execução local](../local-ai/README.md)

Data dos ensaios: **04/12/2026** (horário de Brasília). Ambiente: Windows 11 + WSL2 Ubuntu; Java 25; Spring Boot 4.0.5; Spring AI 2.0.0-M4; Docker Desktop + MySQL; Ollama, Faster Whisper e Piper locais.

Este documento resume resultados observados no terminal do desenvolvedor. Os dados são despesas fictícias de demonstração. Não são capturas inventadas nem resultados hipotéticos. Áudios pessoais, chaves e logs brutos com caminhos locais não são publicados.

<a name="ev-nav"></a>

## Navegação rápida

- [Validação e precisão financeira](#ev-financeiro)
- [Regressão automatizada](#ev-regressao)
- [Homologação do gateway](#ev-gateway)
- [Cadastro por voz](#ev-cadastro)
- [Consulta por voz](#ev-consulta)
- [Reprodutibilidade e limites](#ev-limites)

---

<a name="ev-financeiro"></a>

## 1. Validação e precisão financeira

- O projeto-base retornava o valor 8590,0 para uma entrada de 8590 centavos.
- Após a evolução, o mesmo registro retornou R$ 85,90, preservando o identificador.
- Uma nova entrada válida de R$ 12,99 retornou HTTP 201.
- Oito casos de entrada inválida retornaram HTTP 400: zero, negativo, descrição vazia, descrição extensa, categoria ausente, centavos fracionários, estouro numérico e valor ausente.
- A contagem mudou de 1 para 2 registros; somente o registro válido foi incluído.

[↑ Voltar à navegação rápida](#ev-nav)

<a name="ev-regressao"></a>

## 2. Regressão automatizada final

| Suíte | Total | Aprovados | Falhas | Erros |
| --- | ---: | ---: | ---: | ---: |
| FinVoiceTransactionTest (JUnit / Mockito) | 21 | 21 | 0 | 0 |
| GatewayTests (unittest, motores simulados) | 16 | 16 | 0 | 0 |
| **Total** | **37** | **37** | **0** | **0** |

Trechos representativos da saída de regressão 07F.2:

```text
BUILD SUCCESSFUL in 12s
TOTAL: 21
APROVADOS: 21
FALHAS: 0
ERROS: 0
IGNORADOS: 0
REGRESSAO JAVA - PASS

Ran 16 tests in 0.526s
OK
REGRESSAO GATEWAY - PASS

ETAPA 07F.2 - PASS
```

Relatório original gerado em Downloads (não versionado): `FinVoice_Etapa_07F_2_Resultado.txt`.

SHA-256 informado pelo executor:

```text
5f96684ea2d691032b6b55b38a3caea1d323bdcc401a368cb0165e428378725e
```

O hash identifica o relatório local específico, não o presente resumo.

[↑ Voltar à navegação rápida](#ev-nav)

<a name="ev-gateway"></a>

## 3. Homologação real do gateway (07D.2)

- Health check: PASS.
- Transcrição da gravação: “Registre uma despesa de R$ 21,45 na farmácia.”
- Tool Calling (duas rodadas, ferramenta de validação simulada): `{"amount_cents": 2145, "category": "PHARMA"}`.
- Resposta: validação confirmada, sem persistência de dados nessa etapa.
- MP3 de 156465 bytes, decodificação verificada.
- Resultado: PASS.

[↑ Voltar à navegação rápida](#ev-nav)

<a name="ev-cadastro"></a>

## 4. Cadastro por voz ponta a ponta (07E.2)

Fluxo real: cliente → REST → Spring AI → reconhecimento → Ollama → ferramenta Java → MySQL → síntese → resposta MP3.

| Categoria | Antes | Depois |
| --- | ---: | ---: |
| AUTO | 2 | 2 |
| GROCERIES | 0 | 0 |
| PHARMA | 0 | 1 |
| Total | 2 | 3 |

| Campo | Resultado observado |
| --- | --- |
| HTTP | 200 |
| Content-Type | audio/mp3 |
| Latência total | 45,714151 s |
| Categoria | PHARMA |
| Descrição | Despesa na farmácia |
| Valor persistido (reais) | 21,45 |
| MP3 de resposta | 69007 bytes |
| Auditoria de persistência | PASS: exatamente um novo registro; categorias anteriores inalteradas |
| Decodificação do MP3 | PASS |

[↑ Voltar à navegação rápida](#ev-nav)

<a name="ev-consulta"></a>

## 5. Consulta por voz (07F.1)

Comando sintético gerado pelo Piper: “Consulte as despesas da farmacia e informe o valor registrado.”

| Campo | Resultado observado |
| --- | --- |
| HTTP | 200 |
| Content-Type | audio/mp3 |
| Latência total | 21,745804 s |
| MP3 | 71201 bytes |
| Registros adicionados | 0 |
| Registros removidos | 0 |
| Registros modificados | 0 |
| Decodificação do MP3 | PASS |

Os snapshots de conteúdo por categoria antes e depois foram iguais.

### Verificação semântica (07F.2)

O Faster Whisper transcreveu os MP3 gerados, preservando a confirmação de cadastro, a existência da despesa consultada e o valor **21,45** em ambas as respostas. A transcrição apresentou imperfeições de pronúncia/reconhecimento em “R$” e “PHARMA”; os resultados não significam locução perfeita. O valor monetário do registro foi confirmado independentemente pela API REST e pelo estado persistido.

[↑ Voltar à navegação rápida](#ev-nav)

<a name="ev-limites"></a>

## 6. Reprodutibilidade e limites

- Reproduzir usando o perfil local explicitamente e uma base de demonstração.
- Registrar contagem e conteúdo antes/depois dos casos que escrevem dados.
- Não repetir automaticamente uma chamada de cadastro: a falha posterior na síntese não implica rollback.
- Os tempos acima são uma medição por operação no ambiente utilizado, não um benchmark nem SLA.
- Não houve uso de serviços externos pagos na homologação local. A execução usa recursos do computador.
- Segurança de produção, autenticação, confirmação humana, limite de ações e idempotência ficam fora do escopo desta versão educacional.

[↑ Voltar à navegação rápida](#ev-nav)
