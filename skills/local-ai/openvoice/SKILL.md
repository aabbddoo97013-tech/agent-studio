---
name: openvoice
description: Clone a voice with OpenVoice V2 (myshell-ai, MIT) from a short reference clip and synthesise speech in en/es/fr/zh/ja/ko. Use when the user wants voice cloning, text-to-speech with a custom timbre, or asks about OpenVoice. Arabic is not supported by V2.
---

# OpenVoice V2 — instant voice cloning

OpenVoice (myshell-ai/OpenVoice, MIT) clones the *tone colour* of a reference clip (≥ a few
seconds) and can steer emotion, rhythm and accent. V2 (2024) improved quality and added
English, Spanish, French, Chinese, Japanese and Korean. **Arabic is not supported.**

## Install (needs a GPU or patience — CPU inference is slow)

```bash
git clone https://github.com/myshell-ai/OpenVoice
cd OpenVoice && pip install -e .
python -c "import openvoice; print(openvoice.__file__)"
```

Checkpoints are downloaded from HuggingFace (`myshell-ai/OpenVoiceV2`) by the `ToneColorConverter`:
`checkpoints/converter`, `checkpoints/config.json`, plus VAD `assets/bert_vits` for Chinese.

## Minimal usage (from the repo's demo_part2.ipynb)

```python
import torch, torchaudio
from openvoice.api import ToneColorConverter

ckpt = "checkpoints"
tone_color_converter = ToneColorConverter(f"{ckpt}/config.json", device="cuda:0")
tone_color_converter.load_ckpt(f"{ckpt}/converter.pth")

# 1) source audio = text spoken by the BASE speaker (produce it with a TTS such as MeloTTS / OpenAI TTS / edge-tts)
source_se = tone_color_converter.extract_se(torchaudio.load("base.wav")[0], torch.device("cuda:0"))
# 2) reference clip of the voice to clone
target_se  = tone_color_converter.extract_se(torchaudio.load("ref.wav")[0], torch.device("cuda:0"))
# 3) timbre transfer
tone_color_converter.convert(audio_src_path="base.wav", src_se=source_se, tgt_se=target_se,
                             output_path="cloned.wav", message="@openvoice")
```

Style control (`se_extractor` with `tone_color_converter`) and a V2 demo notebook cover accent/emotion.

## How to expose it to Agent Studio

OpenVoice has no server; the clean path is a tiny FastAPI wrapper on the user's machine
(`POST /tts {"text", "voice_id"}` → WAV) and a custom tool. Until that exists, this skill is
reference material: generate the base audio with any TTS, then run the conversion above.

## Consent

Only clone voices you own or have explicit permission to use; watermarking (`message=`) is on by default.
