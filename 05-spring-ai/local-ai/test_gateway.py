"""Testes offline do protocolo com HTTP real e motores simulados.
Nao carregam modelos, nao chamam Ollama, nao usam credenciais e nao alteram MySQL.
"""
import http.client
import json
import threading
import unittest
from unittest.mock import patch
from gateway import Engines, API_KEY, MAX_BODY, MODEL, VOICE, make_server, to_ollama, GatewayError

TRANSCRIPT = "Registre uma despesa de R$ 21,45 na farmácia."
TOOL = {"type": "function", "function": {"name": "validate_transaction",
        "description": "Valida uma transação", "parameters": {"type": "object",
        "properties": {"amount_cents": {"type": "integer"},
                       "category": {"type": "string"}},
        "required": ["amount_cents", "category"]}}}
SPEECH = {"model": "piper-local", "voice": VOICE, "input": "Teste de voz.",
          "response_format": "mp3", "speed": 1.0}
ARGS = {"amount_cents": 2145, "category": "PHARMA"}


class FakeEngines(Engines):
    def __init__(self):
        super().__init__()
        self.last_payload = None

    def ollama(self, payload):
        self.last_payload = payload
        if payload["messages"][-1]["role"] == "tool":
            return {"done": True, "message": {"content": "Despesa validada."},
                    "prompt_eval_count": 12, "eval_count": 4}
        return {"done": True, "message": {"content": "", "tool_calls": [
            {"function": {"index": 0, "name": "validate_transaction", "arguments": ARGS}}]},
            "prompt_eval_count": 10, "eval_count": 5}

    def transcribe(self, audio, suffix):
        if not audio or suffix != ".m4a":
            raise ValueError("audio")
        return TRANSCRIPT

    def speak(self, text):
        return b"ID3fake-test-only"


class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engines = FakeEngines()
        cls.server = make_server(0, cls.engines)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def request(self, path, data=None, content_type="application/json", auth=API_KEY, method=None, chunked=False):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        headers = {"Content-Type": content_type}
        if auth is not None:
            headers["Authorization"] = "Bearer " + auth
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        try:
            if chunked:
                conn.request("POST", path, [data[:5], data[5:]], headers, encode_chunked=True)
            else:
                conn.request(method or ("GET" if data is None else "POST"), path, data, headers)
            response = conn.getresponse()
            return response.status, response.getheader("Content-Type"), response.read()
        finally:
            conn.close()

    def multipart(self, fmt="text", filename="command.m4a"):
        boundary = "finvoice-test-boundary"
        def part(name, value):
            return f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        body = part("model", "whisper-small-local") + part("language", "pt") + part("response_format", fmt)
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                 f'Content-Type: audio/mp4\r\n\r\n').encode() + b"fake\x00audio" + f"\r\n--{boundary}--\r\n".encode()
        return body, "multipart/form-data; boundary=" + boundary

    def test_health(self):
        status, _, body = self.request("/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["mode"], "local")

    def test_transcription_text(self):
        body, ctype = self.multipart()
        status, content, result = self.request("/v1/audio/transcriptions", body, ctype)
        self.assertEqual((status, content, result.decode()), (200, "text/plain; charset=utf-8", TRANSCRIPT))

    def test_transcription_json(self):
        body, ctype = self.multipart("json")
        status, _, result = self.request("/v1/audio/transcriptions", body, ctype)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(result)["text"], TRANSCRIPT)

    def test_chunked_multipart(self):
        body, ctype = self.multipart()
        self.assertEqual(self.request("/v1/audio/transcriptions", body, ctype, chunked=True)[0], 200)

    def test_invalid_audio_extension(self):
        body, ctype = self.multipart(filename="../../evil.exe")
        self.assertEqual(self.request("/v1/audio/transcriptions", body, ctype)[0], 400)

    def test_speech_contract(self):
        status, ctype, data = self.request("/v1/audio/speech", SPEECH)
        self.assertEqual((status, ctype, data), (200, "audio/mpeg", b"ID3fake-test-only"))

    def test_reject_external_speech_model(self):
        self.assertEqual(self.request("/v1/audio/speech", {**SPEECH, "model": "remote"})[0], 400)

    def test_reject_blank_speech(self):
        self.assertEqual(self.request("/v1/audio/speech", {**SPEECH, "input": " "})[0], 400)

    def test_two_round_tool_calling(self):
        messages = [{"role": "system", "content": "Valide despesas."},
                    {"role": "user", "content": TRANSCRIPT}]
        request = {"model": MODEL, "messages": messages, "tools": [TOOL], "stream": False}
        status, _, body = self.request("/v1/chat/completions", request)
        self.assertEqual(status, 200)
        choice = json.loads(body)["choices"][0]
        self.assertEqual(choice["finish_reason"], "tool_calls")
        assistant = choice["message"]
        call = assistant["tool_calls"][0]
        self.assertEqual(json.loads(call["function"]["arguments"]), ARGS)
        self.assertEqual(self.engines.last_payload["tools"], [TOOL])
        self.assertFalse(self.engines.last_payload["think"])
        request["messages"] = messages + [assistant, {"role": "tool", "tool_call_id": call["id"],
            "name": "validate_transaction", "content": '{"success":true}'}]
        status, _, body = self.request("/v1/chat/completions", request)
        self.assertEqual(status, 200)
        choice = json.loads(body)["choices"][0]
        self.assertEqual(choice["finish_reason"], "stop")
        self.assertEqual(choice["message"]["content"], "Despesa validada.")
        self.assertEqual(self.engines.last_payload["messages"][-1]["tool_name"], "validate_transaction")
        self.assertEqual(self.engines.last_payload["messages"][-2]["tool_calls"][0]["function"]["arguments"], ARGS)

    def test_reject_unknown_tool_id(self):
        with self.assertRaises(GatewayError):
            to_ollama({"model": MODEL, "messages": [{"role": "tool", "tool_call_id": "missing", "content": "{}"}]})

    def test_reject_external_model(self):
        self.assertEqual(self.request("/v1/chat/completions", {"model": "gpt-4o"})[0], 400)

    def test_reject_streaming(self):
        self.assertEqual(self.request("/v1/chat/completions", {"model": MODEL, "stream": True})[0], 400)

    def test_reject_real_or_missing_key(self):
        self.assertEqual(self.request("/v1/audio/speech", SPEECH, auth=None)[0], 401)
        self.assertEqual(self.request("/v1/audio/speech", SPEECH, auth="wrong-key")[0], 401)

    def test_reject_invalid_json(self):
        self.assertEqual(self.request("/v1/audio/speech", b"{bad")[0], 400)

    def test_reject_unknown_route(self):
        self.assertEqual(self.request("/v1/models", {})[0], 404)

    def test_no_cloud_fallback(self):
        with patch("gateway.subprocess.run", side_effect=FileNotFoundError) as runner:
            with self.assertRaises(GatewayError) as ctx:
                Engines().ollama({"model": MODEL})
            self.assertEqual(ctx.exception.status, 502)
            cmd = runner.call_args.args[0]
            self.assertEqual(cmd[-1], "http://127.0.0.1:11434/api/chat")
            self.assertIn("--noproxy", cmd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
