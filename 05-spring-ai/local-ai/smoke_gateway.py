"""Homologacao real do gateway (sem executar uma ferramenta financeira).
Uso: python smoke_gateway.py caminho/audio.m4a caminho/resposta-nova.mp3
"""
import json
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen, ProxyHandler, build_opener
from urllib.error import HTTPError
import uuid
from gateway import API_KEY, MODEL, VOICE, MAX_AUDIO

BASE = "http://127.0.0.1:11500"
client = build_opener(ProxyHandler({}))


def call(path, data=None, content_type="application/json"):
    if isinstance(data, dict):
        data = json.dumps(data, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": "Bearer " + API_KEY, "Content-Type": content_type}
    try:
        with client.open(Request(BASE + path, data=data, headers=headers), timeout=250) as response:
            return response.headers.get("Content-Type"), response.read()
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        sys.exit(f"BLOQUEADO: {path} HTTP {error.code}: {detail[:300]}")


def main():
    if len(sys.argv) != 3:
        sys.exit("Uso: smoke_gateway.py AUDIO.mp4 RESPOSTA.mp3")
    audio, output = map(Path, sys.argv[1:])
    if not audio.is_file() or not 0 < audio.stat().st_size <= MAX_AUDIO:
        sys.exit("BLOQUEADO: audio inexistente ou superior a 8 MB.")
    if output.exists():
        sys.exit("BLOQUEADO: arquivo de resposta ja existente.")

    print("=== GATEWAY LOCAL ===", flush=True)
    _, body = call("/health")
    health = json.loads(body)
    assert health["mode"] == "local" and health["chat"] == MODEL
    print("HEALTH - PASS", flush=True)

    print("\n=== TRANSCRICAO REAL VIA HTTP ===", flush=True)
    boundary = uuid.uuid4().hex
    parts = b""
    for name, value in {"model": "whisper-small-local", "language": "pt", "response_format": "text"}.items():
        parts += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
    parts += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="command{audio.suffix.lower()}"\r\n'
              f'Content-Type: application/octet-stream\r\n\r\n').encode() + audio.read_bytes()
    parts += f"\r\n--{boundary}--\r\n".encode()
    content_type, data = call("/v1/audio/transcriptions", parts, "multipart/form-data; boundary=" + boundary)
    assert "text/plain" in content_type
    text = data.decode("utf-8")
    print(text, flush=True)
    assert "21,45" in text and "farmácia" in text.lower(), "Transcricao divergente do audio de referencia."
    print("TRANSCRICAO - PASS", flush=True)

    print("\n=== TOOL CALLING EM DUAS RODADAS (SEM BANCO) ===", flush=True)
    tool = {"type": "function", "function": {"name": "validate_transaction",
        "description": "Valida o valor em centavos inteiros e categoria de uma despesa.",
        "parameters": {"type": "object", "properties": {
            "amount_cents": {"type": "integer", "description": "Valor em centavos inteiros"},
            "category": {"type": "string", "enum": ["PHARMA", "AUTO", "GROCERIES"]}},
            "required": ["amount_cents", "category"]}}}
    messages = [{"role": "system", "content": "Voce valida despesas. Use validate_transaction uma unica vez. Converta reais em centavos. Farmacia e PHARMA. Apos o resultado da ferramenta, responda em portugues sem chamar novamente. Nao afirme que salvou: esta e somente uma validacao."},
                {"role": "user", "content": text}]
    request = {"model": MODEL, "messages": messages, "tools": [tool], "stream": False}
    _, data = call("/v1/chat/completions", request)
    choice = json.loads(data)["choices"][0]
    assert choice["finish_reason"] == "tool_calls"
    assistant = choice["message"]
    calls = assistant["tool_calls"]
    assert len(calls) == 1
    tool_call = calls[0]
    assert tool_call["function"]["name"] == "validate_transaction"
    args = json.loads(tool_call["function"]["arguments"])
    print("Argumentos:", json.dumps(args, ensure_ascii=False), flush=True)
    assert args == {"amount_cents": 2145, "category": "PHARMA"}, "Argumentos incorretos."
    # Apenas uma resposta de teste; nenhuma transacao e persistida.
    request["messages"] = messages + [assistant, {
        "role": "tool", "tool_call_id": tool_call["id"], "name": "validate_transaction",
        "content": json.dumps({"success": True, "message": "Validacao de teste aprovada; nao houve persistencia."})}]
    _, data = call("/v1/chat/completions", request)
    choice = json.loads(data)["choices"][0]
    assert choice["finish_reason"] == "stop" and not choice["message"].get("tool_calls"), "Modelo repetiu a ferramenta."
    response = choice["message"]["content"].strip()
    assert response, "Resposta final vazia."
    print("Resposta:", response, flush=True)
    print("TOOL CALLING - PASS", flush=True)

    print("\n=== SINTESE REAL VIA HTTP ===", flush=True)
    ctype, mp3 = call("/v1/audio/speech", {"model": "piper-local", "voice": VOICE,
                         "input": response, "response_format": "mp3", "speed": 1.0})
    assert ctype == "audio/mpeg" and len(mp3) > 1000, "Resposta nao parece audio."
    with output.open("xb") as f:
        f.write(mp3)
    import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error",
                    "-i", str(output), "-f", "null", "-"], check=True)
    print(f"MP3: {output} ({len(mp3)} bytes, decodificacao verificada)")
    print("\nETAPA 07D.2 - PASS")


if __name__ == "__main__":
    main()
