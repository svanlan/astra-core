from astra_core.speech_text import SpokenStream


def test_spoken_stream_sanitizes_thinking_and_streams_sentences():
    stream = SpokenStream('Explain it')
    assert stream.push('<think>private chain') == ''
    assert stream.push('</think>First complete sentence. ') == 'First complete sentence.'
    assert stream.push('Second sentence. ') == ' Second sentence.'
    assert stream.push('Would you like me to explain more?') == ''
    assert stream.push('', final=True) == ''


def test_incomplete_speech_is_flushed_once():
    stream = SpokenStream('Explain')
    assert stream.push('A fragment') == ''
    assert stream.push('', final=True) == 'A fragment'
    assert stream.push('', final=True) == ''


def test_display_context_remains_local_reference_data(tmp_path):
    from test_intelligence import Model, terminal
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from fastapi.testclient import TestClient
    from uuid import uuid4
    local = Model('ollama')
    router = Router(AIConfig(db=tmp_path/'memory.sqlite'), local)
    with TestClient(create_app(Config(api_key='only-for-testing'), router=router)) as client:
        headers, _ = terminal(client)
        result = client.post('/v1/ai/turn', headers=headers, json={
            'id': str(uuid4()), 'text': 'Explain the currently displayed result',
            'visual_context': 'REFERENCE_FIXTURE: recipe serves four'})
        assert result.status_code == 200
        assert any('REFERENCE_FIXTURE' in str(item) for item in local.calls[-1][1])
        assert client.post('/v1/ai/turn', headers=headers, json={
            'id': str(uuid4()), 'text': 'Explain', 'visual_context': 'x'*2001}).status_code == 422


def test_visual_and_interrupted_context_do_not_enter_cloud(tmp_path):
    from test_intelligence import Model, terminal
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from fastapi.testclient import TestClient
    from uuid import uuid4
    local, cloud = Model('ollama'), Model('openai')
    router = Router(AIConfig(db=tmp_path/'memory.sqlite', cloud_enabled=True, openai_key='fixture', openai_model='fixture-model'), local, cloud)
    with TestClient(create_app(Config(api_key='only-for-testing'), router=router)) as client:
        headers, _ = terminal(client)
        assert client.post('/v1/ai/preferences', headers=headers, json={
            'mode': 'CLOUD_PREFERRED', 'cloud_allowed': True, 'cloud_context': True}).status_code == 200
        result = client.post('/v1/ai/turn', headers=headers, json={
            'id': str(uuid4()), 'text': 'Explain the currently displayed result', 'allow_cloud': True,
            'visual_context': 'PRIVATE_DISPLAY_FIXTURE', 'interrupted_response': 'PRIVATE_PARTIAL_FIXTURE'})
        assert result.status_code == 200
        assert result.json()['provider'] == 'openai'
        assert 'PRIVATE_' not in str(cloud.calls)


def test_fast_commands_bypass_inference_but_keep_async_memory(tmp_path):
    from test_intelligence import Model, terminal
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from uuid import uuid4
    model = Model('ollama')
    app = create_app(Config(api_key='only-for-testing'), router=Router(AIConfig(db=tmp_path/'m.sqlite'), model))
    jobs = []
    def enqueue(text, **kwargs):
        jobs.append(text)
        return {'ack': 'Queued for background processing.'}
    app.state.memory_jobs = SimpleNamespace(detect_and_enqueue=enqueue)
    with TestClient(app) as client:
        headers, _ = terminal(client)
        assert client.post('/v1/ai/turn', headers=headers, json={'id': str(uuid4()), 'text': 'What time is it?'}).status_code == 200
        assert jobs == [] and model.calls == []
        r = client.post('/v1/ai/turn', headers=headers, json={'id': str(uuid4()), 'text': 'Remember that my preference is quiet mornings'})
        assert r.json()['model'] == 'memory queue'
        assert len(jobs) == 1 and model.calls == []


def test_technical_pronunciation_keeps_frequency_units_natural():
    from astra_core.api import prepare_speech
    assert prepare_speech('2.4GHz and 48kHz') == '2.4 gigahertz and 48 kilohertz'


def test_spoken_generation_emits_clean_sentences_before_final(tmp_path):
    import json
    from uuid import uuid4
    from test_intelligence import terminal
    from test_streaming_voice import StreamingModel
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from fastapi.testclient import TestClient
    with TestClient(create_app(Config(api_key='only-for-testing'), router=Router(
            AIConfig(db=tmp_path/'m.sqlite'), StreamingModel('ollama')))) as client:
        headers, _ = terminal(client)
        response = client.post('/v1/ai/turn/stream', headers=headers, json={
            'id': str(uuid4()), 'text': 'Explain neutron stars', 'language': 'en'})
        events = [json.loads(line) for line in response.text.splitlines()]
        assert [e['type'] for e in events] == ['delta', 'delta', 'final']
        assert ''.join(e['text'] for e in events[:-1]) == events[-1]['turn']['response']


def test_adult_conversation_saved_and_used_by_followup(tmp_path, monkeypatch):
    import sqlite3
    from uuid import uuid4
    from fastapi.testclient import TestClient
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from astra_core.nexus_admin import AdminStore
    from astra_core.providers import Answer
    from test_intelligence import Model, terminal

    monkeypatch.setattr(AdminStore, 'effective', lambda self, tid: (0, self.defaults.model_copy(update={'profile':'adult'})))
    class ReferenceModel(Model):
        async def answer(self, instructions, messages):
            self.calls.append((instructions, messages))
            response = 'The capital of France is Paris.' if len(self.calls) == 1 else ('Paris is in France.' if any(m['role']=='assistant' and 'Paris' in m['content'] for m in messages[:-1]) else 'That is in the United States.')
            return Answer(response, 'ollama', 'reference-fixture')
    model = ReferenceModel('ollama')
    router = Router(AIConfig(db=tmp_path/'m.sqlite'), model)
    cfg = Config(api_key='only-for-testing')
    with TestClient(create_app(cfg, router=router)) as client:
        headers, _ = terminal(client)
        for text in ('What is the capital of France?', 'What country is that in?'):
            result=client.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':text,'language':'en'})
            assert result.status_code == 200
        assert result.json()['response'] == 'Paris is in France.'
        history = client.get('/v1/ai/state',headers=headers).json()['history']
        assert len(history) == 2 and history[0]['response'] == 'The capital of France is Paris.'
    # Restart proves saved context is durable, not merely held by the previous process.
    with TestClient(create_app(cfg, router=router)) as client:
        assert len(client.get('/v1/ai/state',headers=headers).json()['history']) == 2
        result=client.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':'What country is that in?','language':'en'})
        assert result.json()['response'] == 'Paris is in France.'
        assert client.post('/v1/ai/preferences',headers=headers,json={'memory_enabled':False}).status_code == 200
        assert client.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':'Unsaved adult conversation marker'}).status_code == 200
        assert client.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':'Refer to the unsaved marker'}).status_code == 200
        assert any('Unsaved adult conversation marker' in m['content'] for m in model.calls[-1][1])
    with sqlite3.connect(router.config.db) as db:
        assert db.execute("SELECT count(*) FROM message WHERE content='Unsaved adult conversation marker'").fetchone()[0] == 0


def test_early_clause_is_opt_in_lossless_and_keeps_existing_cleanup():
    first = 'Stars produce their own light through nuclear fusion,'
    tail = ' while planets reflect the light of nearby stars.'
    legacy = SpokenStream('Explain')
    assert legacy.push(first) == ''
    stream = SpokenStream('Explain', early_clause=True)
    assert stream.push('<think>hidden</think>' + first) == first
    assert stream.push(tail) == tail
    assert stream.push('', final=True) == ''
    assert stream.emitted == first + tail
    assert stream.push(' Would you like me to explain more?') == ''
    numeric = SpokenStream('Explain', early_clause=True)
    assert numeric.push('The actual ratio is 1,000 to 2.4 and more') == ''
    short = SpokenStream('Explain', early_clause=True)
    assert short.push('Well, ') == ''
