# FinVoice AI — Budgeting API

**API de orçamento pessoal com reconhecimento de fala, Tool Calling e persistência financeira.**

Projeto educacional de Luiz André de Souza, desenvolvido como evolução do módulo Spring AI da DIO / Itaú. A solução conserva o projeto-base em Java e acrescenta regras de integridade monetária e um perfil de execução local.

[Voltar à página inicial](../README.md) · [Guia de execução local](local-ai/README.md) · [Evidências de homologação](docs/EVIDENCIAS.md)

<a name="mod-nav"></a>

## Navegação rápida

- [Problema e solução](#mod-problema)
- [Evoluções implementadas](#mod-evolucoes)
- [Arquitetura e tecnologias](#mod-arquitetura)
- [Instalação e execução](#mod-execucao)
- [Endpoints e exemplos](#mod-endpoints)
- [Testes e resultados](#mod-testes)
- [Aprendizados e decisões](#mod-aprendizados)
- [Limitações e evolução futura](#mod-limites)
- [Créditos](#mod-creditos)
- [Documentação original DIO](#mod-original)

---

<a name="mod-problema"></a>

## 1. Problema e solução

Registrar gastos manualmente pode exigir várias interações. O FinVoice AI oferece uma interface por voz: a pessoa envia uma gravação, a API interpreta a intenção, executa uma função financeira real e devolve uma resposta em áudio.

Exemplo demonstrado: **“Registre uma despesa de R$ 21,45 na farmácia.”**

O modelo identifica a categoria `PHARMA` e 2145 centavos. O domínio Java valida os dados, o MySQL persiste a despesa e a API retorna um MP3 de confirmação. Também é possível consultar os gastos da categoria, sem alterar as transações.

Não são efetuados pagamentos, transferências ou operações em contas bancárias.

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-evolucoes"></a>

## 2. Evoluções implementadas

| Melhoria | Decisão técnica |
| --- | --- |
| Precisão monetária | Entrada e persistência em centavos inteiros (`long`); saída em reais com `BigDecimal.valueOf(amount, 2)`. |
| Validação no domínio | Descrição não vazia e até 255 caracteres, categoria obrigatória e valor positivo; centavos fracionários e valores fora de `long` são rejeitados. |
| Tool Calling com validação | A ferramenta de registro delega ao mesmo caso de uso da API REST e devolve `success=false` se a validação de domínio falhar. |
| Tratamento REST | Erros de domínio retornam HTTP 400 em Problem Detail. |
| Execução local | Perfil Spring `local` usa um gateway HTTP de loopback para integrar os motores locais; preserva a configuração padrão do projeto-base. |
| Testes | 21 testes Java e 16 testes do gateway, além de testes reais de REST, voz e persistência. |

A interpretação da intenção é probabilística; as regras de validade do registro ficam no código de domínio, não no modelo. O prompt orienta o modelo a não inventar valores nem registrar despesas diante de ambiguidade.

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-arquitetura"></a>

## 3. Arquitetura e fluxo

```mermaid
flowchart TD
    U[Cliente: áudio M4A ou WAV] --> R[POST /transactions/ai]
    R --> STT[Spring AI: TranscriptionModel]
    STT --> G1[Gateway local: Faster Whisper]
    G1 --> C[Spring AI: ChatClient]
    C --> G2[Gateway local: Ollama Qwen 3.5]
    G2 --> T{Tool Calling no Java}
    T --> P[PersistTransactionTool]
    T --> L[ListTransactionsByCategoryUseCase]
    REST[POST /transactions] --> UC[PersistTransactionUseCase]
    P --> UC
    UC --> D[Transaction: regras de domínio]
    D --> REP[TransactionRepository]
    L --> REP
    REP --> DB[(MySQL / JPA)]
    DB --> C
    C --> S[Spring AI: TextToSpeechModel]
    S --> G3[Gateway local: Piper]
    G3 --> MP3[HTTP 200: resposta MP3]
```

- `domain`: entidades, identificadores, categorias e contrato de repositório.
- `application`: casos de uso de cadastro e consulta e contratos de entrada/saída.
- `infrastructure`: adaptadores HTTP, JPA e Tool Calling.
- `local-ai`: tradutor de protocolo entre os clientes Spring AI e os motores locais; não acessa o MySQL nem executa ferramentas financeiras.

No perfil local, o Spring AI continua responsável pela orquestração. O gateway traduz os pedidos do Spring AI para o Ollama nativo e os retornos de ferramentas, sem substituir a lógica Java. Os modelos de reconhecimento e síntese são executados no WSL2.

### Tecnologias

| Camada | Tecnologias |
| --- | --- |
| Backend | Java 25, Spring Boot 4.0.5, Spring AI 2.0.0-M4, Gradle Wrapper |
| Dados | MySQL 9.6, Spring Data JPA, Docker Compose |
| Linguagem | Ollama Windows, `qwen3.5:9b` |
| Reconhecimento de fala | Faster Whisper 1.2.1, modelo small multilíngue CPU int8 |
| Síntese | Piper TTS 1.4.2, voz `pt_BR-faber-medium`, imageio-ffmpeg 0.6.0 |
| Gateway | Python 3.10+, biblioteca padrão HTTP |
| Qualidade | JUnit 5, Mockito, unittest, curl e Git |

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-execucao"></a>

## 4. Instalação e execução local

**Cenário homologado:** Windows 11, WSL2 Ubuntu 22.04, VS Code conectado ao WSL, Docker Desktop com integração WSL, JDK 25 e Ollama no Windows.

1. Clone o repositório e abra o módulo no WSL:

```bash
git clone https://github.com/brodyandre/finvoice-ai-budgeting-api.git
cd finvoice-ai-budgeting-api/05-spring-ai
```

2. Instale o JDK 25 no WSL. O script de inicialização espera o JDK em `$HOME/.local/jdks/temurin-25`; se utilizar outro caminho, ajuste o script à sua instalação. Confirme o Docker Desktop iniciado e `docker version` funcional.

3. No Windows, instale e inicialize o Ollama; no PowerShell, obtenha o modelo caso ainda não esteja instalado:

```powershell
ollama pull qwen3.5:9b
ollama list
```

4. Prepare o ambiente Python e os modelos conforme o [guia de execução local](local-ai/README.md). O primeiro download requer internet e espaço em disco; as inferências da configuração homologada são locais. Não há cobrança por chamadas aos motores executados no próprio computador. O computador ainda consome recursos, como CPU/GPU, memória e energia.

5. No WSL, inicie o gateway (terminal 1):

```bash
PYTHONDONTWRITEBYTECODE=1 "$HOME/.local/finvoice-ai/.venv/bin/python" local-ai/gateway.py
```

6. Em outro terminal WSL, no módulo `05-spring-ai`, inicie a API:

```bash
bash local-ai/run-spring-local.sh
```

O script ativa o perfil `local`, usa somente endereços de loopback para comunicação com os motores e configura uma credencial fictícia (`finvoice-local-only`). A API fica em `http://127.0.0.1:8080`, e o gateway em `http://127.0.0.1:11500`. O Ollama é acessado pelo WSL via `curl.exe` e loopback do Windows, porta 11434. A aplicação usa o MySQL pelo Docker Compose.

> O perfil padrão externo da trilha foi mantido como referência. Ele é separado do perfil local e pode exigir credenciais e cobrança. Não é necessário utilizá-lo para reproduzir a demonstração deste projeto.

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-endpoints"></a>

## 5. Endpoints e exemplos

| Método | Rota | Entrada | Saída |
| --- | --- | --- | --- |
| POST | `/transactions` | JSON; `amount` em centavos inteiros | HTTP 201 e valor em reais |
| GET | `/transactions/{category}` | `AUTO`, `GROCERIES` ou `PHARMA` | HTTP 200 e lista |
| POST | `/transactions/ai` | Multipart, campo `file`, áudio | HTTP 200 e MP3 |

### Cadastro e consulta via REST

Utilize dados fictícios e uma base de demonstração:

```bash
curl -i -X POST http://127.0.0.1:8080/transactions \
  -H 'Content-Type: application/json' \
  -d '{"description":"Combustível","category":"AUTO","amount":8590}'

curl -fsS http://127.0.0.1:8080/transactions/AUTO
```

O valor da despesa na resposta será equivalente a 85,90 reais. Para confirmar a validação, envie uma entrada com valor zero ou negativo e verifique HTTP 400 e a ausência de um novo registro:

```bash
curl -i -X POST http://127.0.0.1:8080/transactions \
  -H 'Content-Type: application/json' \
  -d '{"description":"Teste inválido","category":"AUTO","amount":-500}'
```

### Cadastro e consulta por voz

Grave um áudio em português, sem dados pessoais, dizendo “Registre uma despesa de vinte e um reais e quarenta e cinco centavos na farmácia”. Substitua o caminho pelo seu arquivo:

```bash
curl --fail --max-time 600 \
  -X POST http://127.0.0.1:8080/transactions/ai \
  -F 'file=@/caminho/comando.m4a' \
  --output resposta.mp3

curl -fsS http://127.0.0.1:8080/transactions/PHARMA
```

Ouça o MP3 e confira a categoria e o valor persistido. Para consultar, grave “Consulte as despesas da farmácia e informe o valor registrado” e envie uma vez ao mesmo endpoint. Compare os registros antes e depois da consulta: eles devem permanecer idênticos.

**Não reenvie automaticamente um comando de cadastro que falhou na síntese do áudio.** O registro pode já ter sido gravado antes do erro.

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-testes"></a>

## 6. Testes

No módulo `05-spring-ai`, com o JDK 25 selecionado:

```bash
bash ./gradlew test --tests "dio.budgeting.FinVoiceTransactionTest"
(cd local-ai && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_gateway.py)
```

Os testes Java são isolados com Mockito; os testes do gateway usam servidor HTTP real com motores simulados. Ambos dispensam chaves reais e não precisam de uma inferência externa. O [guia local](local-ai/README.md) também descreve a homologação real dos componentes.

### Resultados obtidos em 04/12/2026

| Validação | Resultado |
| --- | --- |
| Regressão financeira Java | **21/21 aprovados** |
| Regressão gateway Python | **16/16 aprovados** |
| Registro por voz, Spring AI e MySQL | **HTTP 200**; uma nova despesa PHARMA de R$ 21,45 |
| Consulta por voz | **HTTP 200**; valor R$ 21,45 reconhecido na resposta; nenhum registro modificado |
| Áudio de resposta | MP3 decodificado nas duas operações |
| Tarifas de chamadas aos motores locais | R$ 0,00 em tarifas de API |

As medições e os critérios estão em [Evidências de homologação](docs/EVIDENCIAS.md). Não são benchmarks nem garantias de desempenho.

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-aprendizados"></a>

## 7. Aprendizados e decisões

- Separar a interpretação da linguagem natural das regras de negócio: o modelo sugere argumentos, o domínio valida.
- Entender o ciclo de Tool Calling: o ChatClient envia a descrição da ferramenta, executa o método Java solicitado e devolve o resultado ao modelo.
- Representar dinheiro como centavos inteiros e converter para reais apenas nas respostas evita a imprecisão de ponto flutuante.
- Separar o provedor de linguagem da lógica financeira torna possível trocar a infraestrutura sem duplicar os casos de uso.
- Testar efeitos reais (registros antes/depois) é tão importante quanto testar respostas HTTP.
- Diferenciar teste unitário, teste de contrato com motores simulados e homologação ponta a ponta com modelos reais.

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-limites"></a>

## 8. Limitações e evolução futura

- Este é um protótipo educacional local, não um produto bancário: não tem autenticação de usuários, autorização, isolamento multiusuário ou controles de produção.
- Validação de formato e valor não garante a intenção do usuário. O modelo pode interpretar comandos incorretamente. Confirmação explícita e idempotência são próximos passos possíveis.
- O português sintetizado apresentou pronúncia imperfeita de símbolos monetários e códigos de categoria; uma melhoria futura é normalizar valores e nomes antes da síntese.
- O desempenho varia conforme o hardware e o tempo de carregamento dos modelos. O fluxo é síncrono; não há streaming nesse perfil.
- Use uma base nova para reproduzir a demonstração. Registros legados inválidos exigem tratamento antes de migração.
- Não versione áudios pessoais, modelos, ambiente virtual, arquivos de chave ou segredos. Não exponha o gateway de desenvolvimento publicamente.

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-creditos"></a>

## Créditos

Evolução do [projeto original da DIO](https://github.com/digitalinnovationone/dio-spring-boot-learning-track/tree/main/05-spring-ai), módulo Spring AI, com base nas aulas da trilha. O código e a documentação de referência da DIO são preservados neste fork.

Referências técnicas: [Spring AI](https://docs.spring.io/spring-ai/reference/index.html), [Ollama](https://docs.ollama.com/capabilities/tool-calling), [Faster Whisper](https://github.com/SYSTRAN/faster-whisper), [Piper](https://github.com/OHF-Voice/piper1-gpl).

---

[↑ Voltar à navegação rápida](#mod-nav)

<a name="mod-original"></a>

## Documentação original do módulo DIO

O material a seguir é o README original do módulo, mantido para referência histórica. As instruções de execução acima são as recomendadas para o perfil local FinVoice AI.

[↑ Voltar à navegação rápida](#mod-nav)

# DIO Spring Boot - Final Project 05: Spring AI (budgeting)

## Introduction

This final module applies Spring AI in a budgeting API while preserving the same layered architecture used across the track.

The goal is to integrate AI capabilities without bypassing domain and use case boundaries.

## Code Context

The project processes voice commands to create and query financial transactions.

Primary flow:

1. Client uploads an audio file.
2. Audio is transcribed into text.
3. The model selects an application tool/use case.
4. The use case persists or queries transaction data.
5. The final response is converted to audio.

## Project Structure

- `src/main/java/dio/budgeting/domain`
  - Domain model and repository contract.
- `src/main/java/dio/budgeting/application`
  - Use cases used by both REST and AI tool calling.
- `src/main/java/dio/budgeting/infrastructure`
  - HTTP adapters, JPA adapters, and integration glue.

## Module-Specific Topics

### Speech-to-text

- Uses `TranscriptionModel` for audio transcription.
- Model settings are configured in `application.properties`.

### Tool calling

- `ChatClient` registers use-case tools.
- `@Tool` methods expose business capabilities to the model.

### Text-to-speech

- `TextToSpeechModel` produces MP3 output from final text.
- AI endpoint returns generated audio.

## Spring AI Documentation

- Spring AI Reference: https://docs.spring.io/spring-ai/reference/index.html
- ChatModel API: https://docs.spring.io/spring-ai/reference/api/chatmodel.html
- ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Tools API: https://docs.spring.io/spring-ai/reference/api/tools.html
- Audio Transcriptions API: https://docs.spring.io/spring-ai/reference/api/audio/transcriptions.html
- Audio Speech API: https://docs.spring.io/spring-ai/reference/api/audio/speech.html

## Shared Architecture References

Common architecture concepts are documented in the root README:

- [DDD layers](../README.md#ddd-layered-architecture)
- [Class vs record](../README.md#java-class-vs-java-record-in-domain-modeling)
- [Strong typed identifiers](../README.md#strong-typed-identifiers)
- [Repository pattern](../README.md#repository-pattern)
- [Use cases and Clean Architecture](../README.md#use-cases-and-clean-architecture)
- [Docker Compose support](../README.md#docker-compose-support-in-development)

## How to Run

Set your OpenAI API key:

```bash
export OPENAI_API_KEY="your_api_key_here"
```

Run the application and tests:

```bash
./gradlew bootRun
./gradlew test
```

## Notes

- Educational final project focused on AI plus architectural discipline.
- External provider integration tests may require active credentials.


[↑ Voltar à navegação rápida](#mod-nav)
