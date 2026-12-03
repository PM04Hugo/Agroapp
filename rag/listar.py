from groq import Groq

EXCLUIR = ("whisper", "guard", "tts", "orpheus", "embed", "safeguard", "playai")

for m in sorted(Groq().models.list().data, key=lambda x: x.id):
    if any(x in m.id.lower() for x in EXCLUIR):
        continue
    print(f"{m.id}  (contexto: {getattr(m, 'context_window', '?')})")