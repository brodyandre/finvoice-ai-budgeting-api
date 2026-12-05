"""Adaptador local do protocolo OpenAI para Spring AI 2.0.0-M4.
Executar no WSL; o Ollama roda no Windows. Nenhuma ferramenta financeira
e executada aqui: essa responsabilidade permanece no ChatClient/Java.
"""
import json
import logging
import os
import subprocess
import tempfile
import threading
import time
import uuid
import wave
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Modelos instalados previamente; nao baixar durante inferencia.
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
BASE = Path.home() / ".local/finvoice-ai"
MODEL = "qwen3.5:9b"
VOICE = "pt_BR-faber-medium"
API_KEY = "finvoice-local-only"
MAX_BODY = 10 * 1024 * 1024
MAX_AUDIO = 8 * 1024 * 1024
PORT = 11500
LOG = logging.getLogger("finvoice")


class GatewayError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def reject(message):
    raise GatewayError(400, "invalid_request", message)


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def object_from_bytes(data):
    try:
        obj = json.loads(data)
    except (ValueError, UnicodeError):
        reject("JSON invalido.")
    if not isinstance(obj, dict):
        reject("Esperado um objeto JSON.")
    return obj


def to_ollama(request):
    """Converte as mensagens de ferramentas, preservando seus argumentos e IDs."""
    if request.get("model") != MODEL:
        reject("Modelo de chat nao autorizado.")
    if request.get("stream", False):
        reject("Streaming nao suportado pelo perfil local.")
    if request.get("n") not in (None, 1):
        reject("Apenas uma resposta por chamada.")
    if request.get("tool_choice") not in (None, "auto", "none"):
        reject("O perfil local aceita tool_choice auto ou none.")
    messages = request.get("messages")
    if not isinstance(messages, list) or not messages:
        reject("Mensagens ausentes.")
    converted, names = [], {}
    for item in messages:
        if not isinstance(item, dict):
            reject("Mensagem invalida.")
        role = item.get("role")
        content = item.get("content") or ""
        # Alguns clientes representam texto como uma lista de partes.
        if isinstance(content, list):
            if not all(isinstance(p, dict) and p.get("type") == "text"
                       and isinstance(p.get("text"), str) for p in content):
                reject("Apenas mensagens de texto sao suportadas.")
            content = "".join(p["text"] for p in content)
        if not isinstance(content, str) or role not in ("system", "user", "assistant", "tool"):
            reject("Conteudo ou papel invalido.")
        message = {"role": role, "content": content}
        if role == "assistant" and item.get("tool_calls"):
            message["tool_calls"] = []
            for idx, call in enumerate(item["tool_calls"]):
                try:
                    fn = call["function"]
                    name, call_id = fn["name"], call["id"]
                    args = fn["arguments"]
                    if isinstance(args, str):
                        args = json.loads(args)
                    if not isinstance(args, dict) or not name or not call_id:
                        raise ValueError()
                except (KeyError, TypeError, ValueError):
                    reject("Chamada de ferramenta invalida.")
                names[call_id] = name
                message["tool_calls"].append({
                    "function": {"index": idx, "name": name, "arguments": args}
                })
        if role == "tool":
            name = names.get(item.get("tool_call_id"))
            if not name:
                reject("Resultado sem chamada de ferramenta correspondente.")
            message["tool_name"] = name
        converted.append(message)
    payload = {
        "model": MODEL, "stream": False, "think": False,
        "messages": converted,
        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 512},
        "keep_alive": "2m",
    }
    tools = request.get("tools")
    if tools and request.get("tool_choice") != "none":
        if not isinstance(tools, list) or any(
            not isinstance(t, dict) or t.get("type") != "function"
            or not isinstance(t.get("function"), dict) for t in tools
        ):
            reject("Apenas ferramentas de funcao sao suportadas.")
        payload["tools"] = tools
    return payload


def from_ollama(result):
    try:
        message = result["message"]
        if not result.get("done") or not isinstance(message, dict):
            raise ValueError()
        answer = {"role": "assistant", "content": message.get("content") or ""}
        calls = []
        for call in message.get("tool_calls") or []:
            fn = call["function"]
            if not isinstance(fn["arguments"], dict) or not fn["name"]:
                raise ValueError()
            calls.append({"id": "call_" + uuid.uuid4().hex,
                          "type": "function",
                          "function": {"name": fn["name"],
                                       "arguments": json_bytes(fn["arguments"]).decode("utf-8")}})
        if calls:
            answer["tool_calls"] = calls
        if not calls and not answer["content"].strip():
            raise ValueError()
        prompt = int(result.get("prompt_eval_count", 0))
        completion = int(result.get("eval_count", 0))
    except (KeyError, TypeError, ValueError, AttributeError):
        raise GatewayError(502, "ollama_response", "Resposta inesperada do modelo local.")
    finish = "tool_calls" if calls else ("length" if result.get("done_reason") == "length" else "stop")
    return {
        "id": "chatcmpl-" + uuid.uuid4().hex,
        "object": "chat.completion", "created": int(time.time()), "model": MODEL,
        "choices": [{"index": 0, "message": answer, "finish_reason": finish}],
        "usage": {"prompt_tokens": prompt, "completion_tokens": completion,
                  "total_tokens": prompt + completion}
    }


class Engines:
    def __init__(self):
        self.whisper = None
        self.voice = None
        self.lock = threading.Lock()

    def ollama(self, payload):
        # Interop WSL -> Windows; endereco fixo, sem proxy e sem repassar credenciais.
        try:
            p = subprocess.run(
                ["curl.exe", "--fail", "--silent", "--show-error", "--noproxy", "*",
                 "--connect-timeout", "5", "--max-time", "180",
                 "-H", "Content-Type: application/json", "--data-binary", "@-",
                 "http://127.0.0.1:11434/api/chat"],
                input=json_bytes(payload), capture_output=True, timeout=190, check=True)
            result = json.loads(p.stdout)
            if not isinstance(result, dict):
                raise ValueError()
            return result
        except (OSError, subprocess.SubprocessError, ValueError, UnicodeError):
            raise GatewayError(502, "ollama_unavailable",
                               "Ollama Windows indisponivel ou tempo limite excedido.")

    def chat(self, request):
        payload = to_ollama(request)
        with self.lock:
            return from_ollama(self.ollama(payload))

    def transcribe(self, audio, suffix):
        from faster_whisper import WhisperModel
        with self.lock, tempfile.TemporaryDirectory(prefix="finvoice-stt-") as tmp:
            path = Path(tmp) / ("input" + suffix)
            path.write_bytes(audio)
            if self.whisper is None:
                self.whisper = WhisperModel("small", device="cpu", compute_type="int8",
                    cpu_threads=4, download_root=str(BASE / "models/whisper"),
                    local_files_only=True)
            segments, _ = self.whisper.transcribe(str(path), language="pt", beam_size=5)
            transcript = " ".join(segment.text.strip() for segment in segments).strip()
        if not transcript:
            raise GatewayError(422, "empty_transcription", "Nenhuma fala reconhecida.")
        return transcript

    def speak(self, text):
        from piper import PiperVoice
        import imageio_ffmpeg
        with self.lock, tempfile.TemporaryDirectory(prefix="finvoice-tts-") as tmp:
            wav, mp3 = Path(tmp) / "speech.wav", Path(tmp) / "speech.mp3"
            if self.voice is None:
                self.voice = PiperVoice.load(str(BASE / "models/piper" / (VOICE + ".onnx")))
            with wave.open(str(wav), "wb") as file:
                self.voice.synthesize_wav(text, file)
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error",
                "-n", "-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "96k", str(mp3)],
                capture_output=True, timeout=60, check=True)
            return mp3.read_bytes()


def parse_audio(content_type, body):
    if not content_type.lower().startswith("multipart/form-data;"):
        reject("Esperado multipart/form-data.")
    try:
        message = BytesParser(policy=default).parsebytes(
            ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode("ascii") + body)
    except (UnicodeError, ValueError):
        reject("Multipart invalido.")
    if not message.is_multipart():
        reject("Multipart invalido.")
    fields, audio, suffix = {}, None, ""
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        data = part.get_payload(decode=True)
        if data is None:
            reject("Parte multipart invalida.")
        if name == "file":
            if audio is not None or not data or len(data) > MAX_AUDIO:
                reject("Envie um unico audio de ate 8 MB.")
            suffix = Path(part.get_filename() or "").suffix.lower()
            if suffix not in (".m4a", ".mp3", ".wav", ".ogg", ".webm", ".flac", ".mp4"):
                reject("Formato de audio nao suportado.")
            audio = data
        else:
            if len(data) > 32768:
                reject("Campo multipart muito extenso.")
            try:
                fields[name] = data.decode("utf-8")
            except UnicodeError:
                reject("Campo multipart invalido.")
    if audio is None:
        reject("Arquivo de audio ausente.")
    if fields.get("model") != "whisper-small-local":
        reject("Modelo de transcricao nao autorizado.")
    if fields.get("language", "pt") != "pt":
        reject("Perfil local configurado para portugues.")
    fmt = fields.get("response_format", "text")
    if fmt not in ("text", "json"):
        reject("Formato de transcricao deve ser text ou json.")
    return audio, suffix, fmt


def read_speech(request):
    if request.get("model") != "piper-local" or request.get("voice") != VOICE:
        reject("Modelo ou voz nao autorizados.")
    if request.get("response_format", "mp3") != "mp3":
        reject("Formato de sintese deve ser mp3.")
    if request.get("speed", 1.0) != 1.0:
        reject("Perfil local usa velocidade 1.0.")
    text = request.get("input")
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        reject("Texto de sintese deve conter 1 a 4096 caracteres.")
    return text


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, fmt, *args):
        # Nao registrar audio, transcricao, argumentos financeiros ou chaves.
        pass

    def send_payload(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data):
        self.send_payload(status, "application/json", json_bytes(data))

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "up", "mode": "local", "chat": MODEL,
                                "transcription": "whisper-small-local", "speech": VOICE})
        else:
            self.send_json(404, {"error": {"message": "Rota inexistente."}})

    def read_body(self):
        # RestClient pode enviar multipart/JSON em HTTP chunked.
        transfer = self.headers.get("Transfer-Encoding")
        if transfer:
            if transfer.lower().strip() != "chunked" or self.headers.get("Content-Length"):
                reject("Enquadramento HTTP invalido.")
            chunks = bytearray()
            while True:
                line = self.rfile.readline(128)
                if not line.endswith(b"\r\n"):
                    reject("Chunk invalido.")
                try:
                    size = int(line.split(b";", 1)[0].strip(), 16)
                except ValueError:
                    reject("Chunk invalido.")
                if size < 0 or len(chunks) + size > MAX_BODY:
                    raise GatewayError(413, "payload_size", "Limite de requisicao: 10 MB.")
                if size == 0:
                    # Nao aceitar trailers arbitrarios neste protocolo local.
                    if self.rfile.readline(128) != b"\r\n":
                        reject("Trailer HTTP nao suportado.")
                    break
                data = self.rfile.read(size)
                if len(data) != size or self.rfile.read(2) != b"\r\n":
                    reject("Chunk incompleto.")
                chunks.extend(data)
            if not chunks:
                reject("Corpo vazio.")
            return bytes(chunks)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            reject("Content-Length invalido.")
        if length <= 0 or length > MAX_BODY:
            raise GatewayError(413, "payload_size", "Limite de requisicao: 10 MB.")
        body = self.rfile.read(length)
        if len(body) != length:
            reject("Corpo incompleto.")
        return body

    def do_POST(self):
        started = time.monotonic()
        status = 500
        try:
            if self.path not in ("/v1/chat/completions", "/v1/audio/transcriptions", "/v1/audio/speech"):
                raise GatewayError(404, "not_found", "Rota inexistente.")
            if self.headers.get("Authorization") != "Bearer " + API_KEY:
                raise GatewayError(401, "unauthorized", "Use apenas a credencial ficticia local.")
            body = self.read_body()
            ctype = self.headers.get("Content-Type", "")
            engines = self.server.engines
            if self.path == "/v1/audio/transcriptions":
                audio, suffix, fmt = parse_audio(ctype, body)
                transcript = engines.transcribe(audio, suffix)
                status = 200
                if fmt == "json":
                    self.send_json(status, {"text": transcript})
                else:
                    self.send_payload(status, "text/plain; charset=utf-8", transcript.encode("utf-8"))
            else:
                if not ctype.lower().startswith("application/json"):
                    reject("Esperado application/json.")
                request = object_from_bytes(body)
                if self.path == "/v1/chat/completions":
                    data = engines.chat(request)
                    status = 200
                    self.send_json(status, data)
                else:
                    audio = engines.speak(read_speech(request))
                    status = 200
                    self.send_payload(status, "audio/mpeg", audio)
        except GatewayError as error:
            status = error.status
            self.send_json(status, {"error": {"message": str(error), "type": error.code, "code": error.code}})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            status = 499
        except Exception as error:
            LOG.error("Falha interna: %s", type(error).__name__)
            status = 500
            self.send_json(status, {"error": {"message": "Falha no motor local. Consulte o terminal do gateway.",
                                            "type": "local_engine_error", "code": "local_engine_error"}})
        finally:
            # Nunca registrar os corpos ou valores financeiros.
            route = self.path if self.path in ("/v1/chat/completions", "/v1/audio/transcriptions", "/v1/audio/speech") else "outra"
            LOG.info("%s HTTP %s %.2fs", route, status, time.monotonic() - started)


def make_server(port=PORT, engines=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.engines = engines or Engines()
    return server


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with make_server() as server:
        LOG.info("FinVoice gateway: http://127.0.0.1:%d | somente IA local", PORT)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            LOG.info("Gateway encerrado.")
