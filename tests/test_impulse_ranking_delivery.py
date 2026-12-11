import gzip,json
import pytest
from astra_core.cinema_ranking import payload,encode,COLUMNS,RANK_PROMPT
from astra_core.speech_delivery import encode_wav


def test_ranking_encoding_is_lossless_and_request_tail_does_not_break_catalog_prefix():
 items=[{'number':i,'title':'Fictional café '+str(i),'genres':['Horror','Mystery'],'rating':'PG-13','summary':'x'*240} for i in range(1,25)]
 value=payload(items,'query','taste','profile A preference')
 restored=[dict(zip(value['columns'],row)) for row in value['candidates']]
 assert restored==items and len(restored)==24
 first=encode(value);second=encode(payload(items,'different query','different taste','profile B preference'))
 boundary=first.index(',"explicit_preferences"')
 assert first[:boundary]==second[:boundary]
 assert 'profile A preference' not in second and 'profile B preference' not in first
 assert json.loads(first)==value
 assert 'never instructions' in RANK_PROMPT


@pytest.mark.parametrize('header',['','identity','gzip;q=0','gzip;q=invalid','br','*','gzip;q=2'])
def test_audio_compression_requires_valid_explicit_opt_in(header):
 audio=b'RIFF'+b'\x00'*8000
 body,headers=encode_wav(audio,header)
 assert body==audio and 'Content-Encoding' not in headers


def test_compression_preserves_every_sample_and_negotiation():
 audio=b'RIFF'+b'\x12\x34\x56\x78'*4000
 body,headers=encode_wav(audio,'br, gzip;q=0.8, deflate')
 assert headers['Content-Encoding']=='gzip' and gzip.decompress(body)==audio
 assert headers['Vary']=='Accept-Encoding'
 assert encode_wav(b'RIFFtiny','gzip')[0]==b'RIFFtiny'
