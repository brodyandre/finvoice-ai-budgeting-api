#!/usr/bin/env bash
# Execute com bash local-ai/run-spring-local.sh a partir de 05-spring-ai.
# Parametros CLI explicitam os tres destinos locais e nao usam chave real.
set -euo pipefail
cd "$(dirname "$0")/.."
export JAVA_HOME="$HOME/.local/jdks/temurin-25"
export PATH="$JAVA_HOME/bin:$PATH"
export OPENAI_API_KEY=finvoice-local-only
export COMPOSE_PROJECT_NAME=finvoice-baseline
# Evita que configuracoes externas selecionem outro endpoint ou outro modelo.
curl --noproxy '*' --max-time 5 -fsS http://127.0.0.1:11500/health >/dev/null
if curl --noproxy '*' --max-time 3 -fsS http://127.0.0.1:8080/transactions/PHARMA >/dev/null 2>&1; then
    echo "BLOQUEADO: a API ja esta em execucao na porta 8080. Pare-a no terminal original."
    exit 1
fi
BASE_URL=http://127.0.0.1:11500
ARGS="--spring.profiles.active=local --server.address=127.0.0.1 --server.port=8080"
ARGS+=" --spring.ai.openai.base-url=$BASE_URL --spring.ai.openai.api-key=finvoice-local-only"
ARGS+=" --spring.ai.openai.chat.base-url=$BASE_URL --spring.ai.openai.chat.api-key=finvoice-local-only"
ARGS+=" --spring.ai.openai.chat.options.model=qwen3.5:9b --spring.ai.model.chat=openai"
ARGS+=" --spring.ai.openai.audio.transcription.base-url=$BASE_URL --spring.ai.openai.audio.transcription.api-key=finvoice-local-only"
ARGS+=" --spring.ai.openai.audio.transcription.options.model=whisper-small-local --spring.ai.model.audio.transcription=openai"
ARGS+=" --spring.ai.openai.audio.speech.base-url=$BASE_URL --spring.ai.openai.audio.speech.api-key=finvoice-local-only"
ARGS+=" --spring.ai.openai.audio.speech.options.model=piper-local --spring.ai.model.audio.speech=openai"
echo "=== FINVOICE AI: PERFIL LOCAL, SEM CREDENCIAL REAL ==="
bash ./gradlew bootRun --no-daemon --max-workers=2 --console=plain --args="$ARGS"
