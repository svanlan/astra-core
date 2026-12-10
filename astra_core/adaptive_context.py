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


def select_facts(text, facts, budget=800):
    mode = selection_mode(text)
    query = terms(text)
    selected = []
    for fact in facts:
        blob = ' '.join(str(fact.get(key, '')) for key in ('name', 'value'))
        if mode != 'full' and not (_STYLE.search(blob) or _REQUIRED.search(blob)) and not query.intersection(terms(blob)):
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
    """Narrow only the already-authorized personal-profile candidate's fields."""
    if selection_mode(text) != 'self_contained':
        return result.get('context_block', '')
    query = terms(text)
    selected = []
    for item in result.get('retrieved', []):
        content = item['text']
        if item.get('source') == 'personal_profile':
            content = '; '.join(line for line in content.split('; ') if _STYLE.search(line) or _REQUIRED.search(line) or query.intersection(terms(line)))
        if content:
            selected.append('- ' + content)
    # Custom/older retrievers may expose only context_block. Do not silently
    # discard their reference data merely because candidate metadata is absent.
    return '\n'.join(selected) if 'retrieved' in result else result.get('context_block', '')
