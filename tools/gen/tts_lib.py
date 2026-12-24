import sherpa_onnx, soundfile as sf, numpy as np, os
B=os.environ.get("TTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "models"))
def kokoro():
    k=B+'/kokoro-multi-lang-v1_1'
    cfg=sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
        kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(model=k+'/model.onnx',voices=k+'/voices.bin',tokens=k+'/tokens.txt',data_dir=k+'/espeak-ng-data',dict_dir=k+'/dict',lexicon=k+'/lexicon-us-en.txt,'+k+'/lexicon-zh.txt'),
        num_threads=4,provider='cpu'),rule_fsts=','.join(k+'/'+f for f in ['phone-zh.fst','date-zh.fst','number-zh.fst']),max_num_sentences=1)
    return sherpa_onnx.OfflineTts(cfg)
def melo():
    k=B+'/vits-melo-tts-zh_en'
    cfg=sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
        vits=sherpa_onnx.OfflineTtsVitsModelConfig(model=k+'/model.onnx',lexicon=k+'/lexicon.txt',tokens=k+'/tokens.txt',dict_dir=k+'/dict'),
        num_threads=4,provider='cpu'),rule_fsts=','.join(k+'/'+f for f in ['phone.fst','date.fst','number.fst']),max_num_sentences=1)
    return sherpa_onnx.OfflineTts(cfg)
def asr():
    k=B+'/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17'
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(model=k+'/model.int8.onnx',tokens=k+'/tokens.txt',num_threads=4,use_itn=True,language='zh')
def recog(r,wav):
    a,sr=sf.read(wav,dtype='float32')
    if a.ndim>1:a=a[:,0]
    s=r.create_stream(); s.accept_waveform(sr,a); r.decode_stream(s); return s.result.text
