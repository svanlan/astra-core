"""Conservative selection of optional reference data, never instructions/history.

Unknown, personal and contextual requests retain the existing bounded data. Only
self-contained questions and social acknowledgments omit demonstrably unrelated
facts. The caller retains ownership, profile and local/cloud policy checks.
"""
import re

_STOP = frozenset('a an the is are was were be been of to for in on and or with from by as do does did what why how explain describe define tell about can could would should please astra'.split())
_PERSONAL = re.compile(r"\b(?:i|me|my|mine|we|us|our|ours|remember|recall|saved|prefer\w*|recommend\w*|suggest\w*|should|actually|corrected|correction|codename|mentioned|first|last|next|before|after|instead|earlier|previous|again|more|this|that|these|those|it|its|them|their|there|same|both)\b", re.I)
_STYLE = re.compile(r'\b(?:communication|verbosity|concise|detailed|brevity|pronunciation|preferred.name|call.me|answer.style|response.style)\b', re.I)
_REQUIRED = re.compile(r"\b(?:allerg\w*|intoleran\w*|medical|safety|authorization|permission|never|must|avoid)\b|do not|don't", re.I)
_SOCIAL = re.compile(r'(?:(?:hi|hello|hey)(?: astra)?|(?:good )?(?:morning|evening|afternoon)|thanks(?: astra)?|thank you(?: astra)?|bye(?: astra)?|goodbye|good night)[.!?, ]*', re.I)
_QUESTION = re.compile(r'^(?:explain|describe|define|what (?:is|are|causes)|why (?:is|are|does|do)|how (?:does|do)|tell me about)\b', re.I)


def terms(text):
    return {word for word in re.findall(r"[\w]+", text.casefold()) if len(word) > 2 and word not in _STOP}


def selection_mode(text):
    value = text.strip()
    if _SOCIAL.fullmatch(value):
        return 'social'
    if not _PERSONAL.search(value) and _QUESTION.search(value) and len(terms(value)) >= 2:
        return 'self_contained'
    return 'full'


_TOPICS = (
    frozenset('food foods meal meals dinner lunch breakfast eat eating recipe recipes cook cooking restaurant restaurants pizza bread dietary allergy allergies'.split()),
    frozenset('bar bars dive drinks drinking beer pub pubs nightlife cocktail cocktails'.split()),
    frozenset('movie movies film films cinema watch watching television tv entertainment plex'.split()),
    frozenset('music song songs album albums listen listening artist artists'.split()),
)
_GENERIC = frozenset('i me my mine we us our ours you your it its that this those these them their same again more actually instead one two thing things prefer preferred preference preferences favorite favourites saved remember recall did know about like likes enjoy enjoys love loves want wants recommend suggest'.split())


def relevance_terms(text):
    query = terms(text) - _GENERIC
    expanded = set(query)
    for topic in _TOPICS:
        if query & topic:
            expanded.update(topic)
    return expanded


def relevant_reference(query, blob):
    return bool(relevance_terms(query) & relevance_terms(blob))


def select_facts(text, facts, budget=800, *, previous_request=''):
    # Pronouns and a request for a recommendation are not permission to inject
    # every preference. Only an explicit request for a profile overview is broad.
    broad = bool(re.search(r"\b(?:what (?:do you know|have you saved|have you remembered) about me|list (?:my |all )?(?:saved )?preferences)\b", text, re.I))
    query = text
    if not relevance_terms(text) and previous_request:
        query += ' ' + previous_request
    selected = []
    for fact in facts:
        blob = ' '.join(str(fact.get(key, '')) for key in ('name', 'value'))
        if not (broad or _STYLE.search(blob) or _REQUIRED.search(blob) or relevant_reference(query, blob)):
            continue
        cost = len(str(fact))
        if cost <= budget:
            selected.append(fact)
            budget -= cost
    return selected


def needs_knowledge(text):
    # Acknowledgments have no new knowledge question. All uncertain requests
    # continue through the existing relevance-ranked, privacy-scoped retriever.
    return selection_mode(text) != 'social'


def select_knowledge(text, result):
    """Filter personal fields even for personal/pronominal/unknown requests."""
    selected = []
    for item in result.get('retrieved', []):
        content = item['text']
        if item.get('source') == 'personal_profile':
            lines = content.split('; ')
            facts = [{'name': '', 'value': line} for line in lines]
            content = '; '.join(f['value'] for f in select_facts(text, facts))
        if content:
            selected.append('- ' + content)
    return '\n'.join(selected) if 'retrieved' in result else result.get('context_block', '')


def select_history(text, messages):
    """Keep references/corrections intact; don't teach a new topic old tangents."""
    if re.search(r"\b(?:this|that|it|these|those|them|again|earlier|previous|said|say|told|mention\w*|remember|recall|instead|actually|correction|continue|the other one|another one)\b", text, re.I):
        return messages
    selected=[]
    for index in range(0,len(messages)-1,2):
        pair=messages[index:index+2]
        if relevant_reference(text,pair[0].get('content','')):
            selected.extend(pair)
    return selected
