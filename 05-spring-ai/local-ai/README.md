# FinVoice AI — ambiente local

Guia de instalação, execução e homologação no **Windows 11 + WSL2**. Os modelos são processados no próprio computador, com Ollama (Qwen 3.5), Faster Whisper e Piper.

[Voltar ao projeto](../README.md) · [Página inicial](../../README.md) · [Evidências](../docs/EVIDENCIAS.md)

<a name="local-nav"></a>

## Navegação rápida

- [Arquitetura local](#local-arquitetura)
- [Pré-requisitos e preparação](#local-preparo)
- [Inicialização e execução](#local-execucao)
- [Testes e homologação](#local-testes)
- [Limites e diagnóstico](#local-limites)
- [Referências](#local-referencias)

---

<a name="local-arquitetura"></a>

## 1. Arquitetura local

O perfil Spring `local` conserva o `ChatClient`, o `TranscriptionModel`, o `TextToSpeechModel` e as ferramentas Java. O gateway HTTP local adapta os pedidos desses clientes para os motores abaixo.

| Função | Motor | Local de execução |
| :--- | :--- | :--- |
| Reconhecimento de fala | Faster Whisper small, CPU int8 | WSL2 |
| Linguagem e Tool Calling | Ollama, `qwen3.5:9b` | Windows |
| Síntese de voz | Piper, `pt_BR-faber-medium` | WSL2 |
| Regras e persistência | Java, Spring Boot, JPA e MySQL | WSL2 / Docker |

O gateway traduz o formato de argumentos e identificadores de ferramentas ao formato nativo do Ollama e reconstrói a resposta esperada pelo Spring AI. O resultado da função Java retorna ao modelo em uma segunda rodada. O gateway não executa ferramentas financeiras nem acessa o banco.

| Serviço | Endereço |
| :--- | :--- |
| API Spring Boot | `127.0.0.1:8080` (WSL2) |
| Gateway | `127.0.0.1:11500` (WSL2) |
| Ollama | `127.0.0.1:11434` (Windows, via `curl.exe`) |

[↑ Voltar à navegação rápida](#local-nav)

<a name="local-preparo"></a>

## 2. Pré-requisitos e preparação

- WSL2 Ubuntu, VS Code remoto WSL, Java 25, Docker Desktop integrado ao WSL.
- Ollama Windows ativo na porta 11434 e modelo `qwen3.5:9b` instalado.
- Python 3.10+ e ambiente virtual em `~/.local/finvoice-ai/.venv`.
- Dependências fixadas em `requirements.txt`. A instalação inicial requer acesso à internet e espaço em disco.
- Modelos Whisper small multilíngue e Piper pt_BR-faber-medium baixados antes da execução.

### Windows: modelo de linguagem

No PowerShell, com o Ollama instalado:

```powershell
ollama pull qwen3.5:9b
ollama list
```

### WSL: dependências e modelos de áudio

A partir do módulo `05-spring-ai`:

```bash
BASE="$HOME/.local/finvoice-ai"
mkdir -p "$BASE/models/piper" "$BASE/models/whisper"

if [ ! -x "$BASE/.venv/bin/python" ]; then
    python3 -m venv "$BASE/.venv"
fi

"$BASE/.venv/bin/python" -m pip install -r local-ai/requirements.txt
"$BASE/.venv/bin/python" -m pip check

"$BASE/.venv/bin/python" -m piper.download_voices \
    --data-dir "$BASE/models/piper" pt_BR-faber-medium

"$BASE/.venv/bin/python" -c 'from faster_whisper import WhisperModel; from pathlib import Path; WhisperModel("small", device="cpu", compute_type="int8", download_root=str(Path.home()/".local/finvoice-ai/models/whisper"))'
```

O gateway usa o cache offline e destinos fixos de loopback. O marcador `finvoice-local-only` é fictício e não é um segredo nem um mecanismo de autenticação para produção.

[↑ Voltar à navegação rápida](#local-nav)

<a name="local-execucao"></a>

## 3. Inicialização e execução

A partir de `05-spring-ai`, no terminal do gateway:

```bash
PYTHONDONTWRITEBYTECODE=1 "$HOME/.local/finvoice-ai/.venv/bin/python" local-ai/gateway.py
```

Em outro terminal, verifique o processo HTTP:

```bash
curl -fsS http://127.0.0.1:11500/health
```

O health check verifica o processo HTTP. Os motores são carregados sob demanda.

Confirme o Docker Desktop iniciado. O script espera o JDK 25 em `$HOME/.local/jdks/temurin-25`; ajuste o caminho no script se a sua instalação for diferente. Encerre uma eventual execução anterior do Spring Boot no próprio terminal com Ctrl+C, sem interromper outros projetos.

No terminal da aplicação:

```bash
bash local-ai/run-spring-local.sh
```

O script seleciona o perfil `local`, a porta 8080, os três destinos locais e o projeto Compose `finvoice-baseline`. Utilize uma base de demonstração.

[↑ Voltar à navegação rápida](#local-nav)

<a name="local-testes"></a>

## 4. Testes e homologação

### Testes isolados do gateway

```bash
(cd local-ai && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_gateway.py)
```

Os 16 testes verificam HTTP real com motores simulados, incluindo a tradução de Tool Calling em duas rodadas.

### Homologação real dos motores

A partir do módulo, com o gateway iniciado:

```bash
PYTHONDONTWRITEBYTECODE=1 "$HOME/.local/finvoice-ai/.venv/bin/python" \
    local-ai/smoke_gateway.py /caminho/finvoice-comando-01.m4a /caminho/resposta-nova.mp3
```

O teste específico espera a gravação “Registre uma despesa de R$ 21,45 na farmácia”. Verifica a transcrição, o resultado da ferramenta de validação simulada (2145 centavos, PHARMA) e a síntese. Não altera o MySQL.

### Teste ponta a ponta

Com a API Spring Boot e o gateway iniciados, use os [endpoints e exemplos do manual](../README.md#mod-endpoints). Confira o MP3, o valor em reais e a diferença dos registros antes/depois de cada operação. Em consultas, não deve existir alteração dos registros.

Os resultados medidos estão em [Evidências de homologação](../docs/EVIDENCIAS.md).

[↑ Voltar à navegação rápida](#local-nav)

<a name="local-limites"></a>

## 5. Limites e diagnóstico

- O gateway é para desenvolvimento local, não para exposição pública.
- Limites de 8 MB por arquivo, 10 MB por requisição e 4096 caracteres na síntese.
- A inferência é sequencial e sem streaming para limitar a memória; o primeiro carregamento pode demorar.
- Se houver HTTP 500 após uma tentativa de cadastro, consulte o banco antes de reenviar. A transação pode ter sido persistida antes da falha na síntese.
- Se o Ollama não responder, confira se está ativo no Windows e se o WSL consegue executar `curl.exe` com destino ao loopback do Windows.
- Modelos, gravações, chaves e ambiente virtual não são versionados.
- A configuração local não recorre a um provedor externo; a preparação inicial dos modelos requer internet.

[↑ Voltar à navegação rápida](#local-nav)

<a name="local-referencias"></a>

## 6. Referências técnicas

- [Spring AI — versão 2.0.0-M4](https://github.com/spring-projects/spring-ai/tree/v2.0.0-M4)
- [Ollama — Tool Calling](https://docs.ollama.com/capabilities/tool-calling)
- [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)
- [Piper](https://github.com/OHF-Voice/piper1-gpl)

[↑ Voltar à navegação rápida](#local-nav)
