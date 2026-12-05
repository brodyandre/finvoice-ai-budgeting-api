# FinVoice AI | Budgeting API

> **Seu orçamento, por voz.**

API REST de orçamento pessoal que transforma comandos falados em operações de cadastro e consulta de despesas, com validação monetária, persistência e resposta em áudio.

Projeto de portfólio de **Luiz André de Souza** · Desafio DIO / Itaú · Java e Spring Boot.

| Stack | Qualidade | Demonstração |
| :--- | :--- | :--- |
| Java 25 · Spring Boot 4.0.5 · Spring AI 2.0.0-M4 | **37/37 testes aprovados** | Cadastro e consulta por voz homologados |

<a name="finvoice-nav"></a>

## Navegação rápida

| Seção | Conteúdo |
| :--- | :--- |
| [Visão geral](#finvoice-visao) | Problema e proposta de solução |
| [Funcionalidades](#finvoice-funcionalidades) | Recursos implementados |
| [Arquitetura e stack](#finvoice-arquitetura) | Organização e tecnologias |
| [Como executar](#finvoice-execucao) | Ambiente, instalação e execução |
| [Resultados](#finvoice-resultados) | Testes e evidências reais |
| [Documentação](#finvoice-docs) | Manual, código e evidências |
| [Créditos e trilha original](#finvoice-trilha) | Referência educacional preservada |

---

<a name="finvoice-visao"></a>

## Visão geral

O registro manual de despesas exige tempo e várias interações. O FinVoice AI recebe uma gravação em português, interpreta a solicitação com **Ollama (Qwen 3.5)**, cadastra ou consulta a despesa e devolve uma resposta em MP3.

**Exemplo:** “Registre uma despesa de R$ 21,45 na farmácia.”

O domínio valida a operação e registra exatamente 2145 centavos no banco. Na consulta, o valor é apresentado em reais. O projeto não movimenta dinheiro, não executa PIX nem acessa contas bancárias.

[↑ Voltar à navegação rápida](#finvoice-nav)

<a name="finvoice-funcionalidades"></a>

## Funcionalidades

- Cadastro e consulta de despesas por voz, além dos endpoints REST convencionais.
- Reconhecimento de fala em português com Faster Whisper e resposta com Piper.
- Tool Calling com Spring AI e execução de funções reais em Java.
- Validação centralizada no domínio e tratamento de entradas inválidas com HTTP 400.
- Centavos inteiros na entrada e na persistência; `BigDecimal` em reais nas respostas.
- Execução dos motores no próprio computador, sem cobrança por chamadas de API.
- Testes automatizados e homologação ponta a ponta com verificação do banco antes e depois.

[↑ Voltar à navegação rápida](#finvoice-nav)

<a name="finvoice-arquitetura"></a>

## Arquitetura e stack

Fluxo funcional simplificado; a orquestração é responsabilidade do Spring Boot. Veja o [fluxo técnico detalhado](05-spring-ai/README.md#mod-arquitetura).

```mermaid
flowchart LR
    A[Áudio] --> B[Spring Boot]
    B --> C[Faster Whisper]
    C --> D[Ollama / Qwen 3.5]
    D --> E[Tool Calling Java]
    E --> F[(MySQL)]
    F --> D
    D --> G[Piper TTS]
    G --> H[MP3]
```

| Responsabilidade | Tecnologia |
| :--- | :--- |
| API e orquestração | Java 25, Spring Boot, Spring AI, Gradle |
| Persistência | Spring Data JPA, MySQL, Docker Compose |
| Linguagem | Ollama, Qwen 3.5 9B |
| Áudio | Faster Whisper, Piper, FFmpeg |
| Adaptador local | Python 3.10+ |
| Qualidade | JUnit, Mockito, unittest |

A integração de serviços não substitui as regras de negócio: a validação e a persistência continuam no domínio e nos casos de uso Java.

[↑ Voltar à navegação rápida](#finvoice-nav)

<a name="finvoice-execucao"></a>

## Como executar

O ambiente homologado utiliza Windows 11, WSL2 Ubuntu, JDK 25, Docker Desktop e Ollama no Windows. O perfil Spring `local` direciona a comunicação para o gateway de loopback.

1. Abra o módulo [05-spring-ai](05-spring-ai/README.md#mod-execucao).
2. Prepare as dependências e os modelos conforme o [guia de execução local](05-spring-ai/local-ai/README.md#local-preparo).
3. Inicie o gateway e, em outro terminal, a aplicação Spring Boot.
4. Consulte os [endpoints e exemplos de requisição](05-spring-ai/README.md#mod-endpoints).

[↑ Voltar à navegação rápida](#finvoice-nav)

<a name="finvoice-resultados"></a>

## Resultados de homologação

| Validação | Resultado observado |
| :--- | :--- |
| Testes financeiros Java | 21/21 aprovados |
| Testes do gateway | 16/16 aprovados |
| Cadastro por voz | HTTP 200; R$ 21,45 persistidos |
| Consulta por voz | HTTP 200; R$ 21,45; banco inalterado |
| Respostas em áudio | MP3 decodificados nas duas operações |

Ensaios realizados em 04/12/2026. Consulte os [critérios, medições e limitações](05-spring-ai/docs/EVIDENCIAS.md). A aplicação é um protótipo educacional e não é um sistema bancário de produção.

[↑ Voltar à navegação rápida](#finvoice-nav)

<a name="finvoice-docs"></a>

## Documentação e código

| Recurso | Link |
| :--- | :--- |
| Manual do projeto | [05-spring-ai/README.md](05-spring-ai/README.md) |
| Instalação e execução local | [local-ai/README.md](05-spring-ai/local-ai/README.md) |
| Evidências verificadas | [EVIDENCIAS.md](05-spring-ai/docs/EVIDENCIAS.md) |
| Código-fonte Java | [src/main/java](05-spring-ai/src/main/java/dio/budgeting) |
| Testes Java | [FinVoiceTransactionTest](05-spring-ai/src/test/java/dio/budgeting/FinVoiceTransactionTest.java) |
| Adaptador e testes Python | [local-ai](05-spring-ai/local-ai) |

[↑ Voltar à navegação rápida](#finvoice-nav)

---

<a name="finvoice-trilha"></a>

## Créditos e material original da trilha DIO

Evolução do [módulo oficial Spring AI da DIO](https://github.com/digitalinnovationone/dio-spring-boot-learning-track/tree/main/05-spring-ai). O material original do repositório é preservado a seguir para referência, navegação dos demais módulos e atribuição de créditos.

[↑ Voltar à navegação rápida](#finvoice-nav)

# DIO Spring Boot Learning Track

This repository contains a DIO Spring Boot learning track organized as incremental modules.

The track starts with architecture foundations and progressively moves through web APIs, data access, security, service integration, and AI-enabled workflows.

<img width="2752" height="1536" alt="unnamed" src="https://github.com/user-attachments/assets/a7bcbe19-4d0c-4395-8696-8c64be22764f" />

## Modules

- [`00-domain-driven-design`](00-domain-driven-design/README.md)  
  DDD foundations with a catalog domain and no web layer.
- [`01-spring-web`](01-spring-web/README.md)  
  REST API design with Spring Web and API documentation with Spring REST Docs.
- [`02-spring-data`](02-spring-data/README.md)  
  Data access in a multi-context application using MySQL, MongoDB, Redis, and PostgreSQL.
- [`03-spring-security`](03-spring-security/README.md)  
  Authentication and authorization with Spring Security in a proposal management API.
- [`04-spring-cloud-openfeign`](04-spring-cloud-openfeign/README.md)  
  External service integration (KYC/AML) using Spring Cloud OpenFeign and resilience patterns.
- [`05-spring-ai`](05-spring-ai/README.md)  
  Final project using Spring AI for speech-to-text, tool calling, and text-to-speech.

## Recommended Study Order

1. [`00-domain-driven-design`](00-domain-driven-design/README.md)
2. [`01-spring-web`](01-spring-web/README.md)
3. [`02-spring-data`](02-spring-data/README.md)
4. [`03-spring-security`](03-spring-security/README.md)
5. [`04-spring-cloud-openfeign`](04-spring-cloud-openfeign/README.md)
6. [`05-spring-ai`](05-spring-ai/README.md)

---

## Shared Architecture Guide

The sections below consolidate architecture topics that are intentionally reused across modules.

### DDD Layered Architecture

Most modules follow the same conceptual split:

```text
domain/          -> business model, invariants, contracts
application/     -> use cases, orchestration, application policies
infrastructure/  -> adapters (HTTP, persistence, external clients, framework glue)
```

Why this matters:

- `domain` stays focused on business language and rules, not framework details.
- `application` coordinates domain behavior for specific user/business actions.
- `infrastructure` can change (database, web transport, external APIs) without forcing core business rewrites.

This separation reduces coupling and supports long-term maintainability.

### Java Class vs Java Record in Domain Modeling

A practical guideline used across the track:

- Use `class` for entities/aggregates that have identity and may evolve behavior over time.
- Use `record` for immutable value objects and DTO-style transport models.

Design trade-offs:

- `class` supports richer lifecycle behavior and controlled mutation.
- `record` reduces boilerplate and makes immutability explicit.

This distinction improves code intent and keeps domain concepts clearer.

### Strong Typed Identifiers

Instead of passing raw primitives (`UUID`, `String`) everywhere, modules wrap identifiers in explicit types such as `BookId`, `TaskId`, `ProposalId`, and `TransactionId`.

Benefits:

- Better compile-time safety (fewer accidental ID mix-ups).
- More expressive signatures (`findById(TaskId id)` communicates intent).
- Cleaner evolution path for ID rules and validation.

### Repository Pattern

The repository contract belongs to the business side, while technology-specific implementations stay in infrastructure.

Pattern used in this repository:

- Domain contract: `XxxRepository` in `domain/`.
- Adapter implementation: JPA/in-memory/etc. in `infrastructure/`.

Architectural impact:

- Business logic depends on abstractions, not persistence frameworks.
- Switching storage technology becomes an adapter change, not a domain rewrite.
- Unit testing use cases becomes simpler with fake/mock repositories.

### Use Cases and Clean Architecture

Each use case models one business capability (for example, create task, list proposals, analyze company risk).

Common flow:

1. Controller/listener receives an external request.
2. It calls one application use case.
3. The use case orchestrates domain objects and repository/gateway contracts.
4. Infrastructure adapters handle persistence or external integrations.

Why this is important:

- Strong single-responsibility boundaries.
- Easier testability and refactoring.
- Better readability of business workflows.

### Docker Compose Support in Development

Several modules include `compose.yml` and Spring Boot Docker Compose support.

Typical local development role:

- Start required infra services (database/cache/message dependencies).
- Keep local setup reproducible for all students.
- Reduce onboarding friction by standardizing environment dependencies.

Note: exact behavior can vary by module configuration and runtime profile.

---

## Quick Start

Choose a module and run its local instructions:

```bash
cd 01-spring-web
./gradlew test
```

For module-specific details, always check each module README from the links above.


[↑ Voltar à navegação rápida](#finvoice-nav)
