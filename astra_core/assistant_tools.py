"""Bounded tool registry. Models choose validated commands; never code, URLs or files."""
import asyncio
import hashlib
import re
import time
from dataclasses import asdict
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .home.tools import Intent, spoken_name
from .home.models import Change, Control, NAMED_COLORS
from .providers import Answer, ProviderError
from .routing import command_text
from .intelligence import SENSITIVE
from .memory_ext import fingerprint


class ToolCall(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name: Literal['health','clock','date','timezone','identity','lighting','scene','observatory','media','timer','remember','unavailable','clarify_room','clarify_remaining']
    arguments: dict=Field(default_factory=dict)


class MediaArgs(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action: Literal['play','pause','resume','stop','next']
    source: str=Field(default='',max_length=80,pattern=r'^[a-z0-9:_-]*$')


class TimerArgs(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action: Literal['create','list','cancel','pause','resume','add']
    seconds: int | None=Field(default=None,strict=True,ge=1,le=86400)
    label: str=Field(default='Timer',max_length=120)
    id: str=Field(default='',max_length=36,pattern=r'^[a-f0-9-]*$')


class ObservationArgs(BaseModel):
    model_config=ConfigDict(extra='forbid')
    category: Literal['Earth','Space','All Sources']='All Sources'
    show: bool=False


class RememberArgs(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name: str=Field(min_length=1,max_length=60)
    value: str=Field(min_length=1,max_length=240)


class SceneArgs(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name: str=Field(min_length=1,max_length=160)


class CommandPlan(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action: Literal['chat','timer_create','timer_list','media_play','media_pause','media_resume','media_stop','observatory','scene']
    target: str=Field(max_length=120)
    seconds: int=Field(strict=True,ge=0,le=86400)

COMMAND_PROMPT = """Classify only explicit user requests to perform an available action.
Quoted, hypothetical, negated, instructions about writing code, and how-to requests are chat.
Use chat when uncertain. Do not invent completed actions or tools. Timer seconds must be an
integer from 1 to 86400. These are Core countdown timers, not appliance controls.
For "start an oven timer for two minutes", use timer_create, target Oven, seconds 120.
Convert ordinary spoken durations to seconds. Media play target must be one of: nasa-iss, mbo-radio, aj4co-radio,
jove-spectrograph, jove-solar-2000, jove-jupiter-samples, loop:goes-east, loop:goes-west.
No music service is configured. Observatory target is Earth, Space or All Sources. Scene
target is the user's scene name and will require confirmation. Always include all three fields: action, target and seconds. Use seconds 0 for non-timers.
Examples:
Could you start an oven timer for two minutes? -> {"action":"timer_create","target":"Oven","seconds":120}
Please pause the radio -> {"action":"media_pause","target":"","seconds":0}
What is a timer? -> {"action":"chat","target":"","seconds":0}
Return only the schema."""

def parse_command(text, previous=None, *, room=''):
    raw=command_text(text)
    value=re.sub(r'^actually[,\s]+','',raw,flags=re.I).casefold()
    value=re.sub(r'^(?:please|could you|would you|can you)\s+','',value)
    value=re.sub(r'\s+for me$','',value)
    if re.search(r"\b(?:don['’]t|shouldn['’]t|wouldn['’]t|can['’]t)\b",value):return None
    if re.search(r'\b(?:do not|dont|never|what if|how (?:do|would|to)|for example)\b',value) or '"' in value:
        return None
    # Common wake-word mistranscriptions are accepted only for these read-only requests.
    clock_text = re.sub(r"^(?:(?:hey\s+)?(?:after|asdra|astro|aster|asra)[,\s]+|and\s+)", "", value)
    clock_text = re.sub(r"\s+", " ", clock_text.replace("’", "'"))
    if re.fullmatch(r"(?:time|(?:what time is it|what(?:'s| is) (?:the )?(?:current |local )?time|tell me the time)(?: right now| now| here)?)", clock_text):
        return ToolCall(name="clock")
    if re.fullmatch(r"(?:what(?:'s| is) (?:today's date|the date|the current date|today)|what (?:day|date) is it(?: today)?|what day of the week is it|what day is today)", clock_text):
        return ToolCall(name="date")
    if re.fullmatch(r"(?:what(?:'s| is) (?:the |my |our |your )?(?:current )?time ?zone|what time ?zone (?:are (?:we|you)|am i) in)", clock_text):
        return ToolCall(name="timezone")
    if value in {"what is your name", "what's your name", "who are you"}:
        return ToolCall(name="identity")
    if value in {"are you using local ai or gpt","are you using local or gpt","system status","core status","who am i","what can you do"}:
        return ToolCall(name='health')
    if re.fullmatch(r"(?:what(?:'s| is) the weather|weather)(?: today)?",value):
        return ToolCall(name='unavailable',arguments={'feature':'Weather'})
    if re.fullmatch(r"(?:how (?:long|much time) (?:is left|remains)(?: on (?:my|the) timer)?|how much time is on (?:my|the) timer)",value):
        if 'timer' in value or (previous or {}).get('timer_focus'):
            return ToolCall(name='timer',arguments={'action':'list'})
        return ToolCall(name='clarify_remaining')
    if value in {'list timers','show timers','what timers are running','timers'}:
        return ToolCall(name='timer',arguments={'action':'list'})
    timer_control=re.fullmatch(r'(pause|resume|cancel) (?:the )?(?:(.+?) )?timer',value)
    if timer_control:return ToolCall(name='timer',arguments={'action':timer_control[1],'label':timer_control[2] or ''})
    timer_add=re.fullmatch(r'add (\d+) (seconds?|minutes?|hours?) to (?:the )?(?:(.+?) )?timer',value)
    if timer_add:return ToolCall(name='timer',arguments={'action':'add','label':timer_add[3] or '', 'seconds':int(timer_add[1])*{'second':1,'minute':60,'hour':3600}[timer_add[2].rstrip('s')]})
    value=re.sub(r'^(set|start) (?:a )?timer for (\w+(?:[- ]\w+)?) (seconds?|minutes?|hours?)$',r'\1 a \2 \3 timer',value)
    match=re.fullmatch(r'(?:set|start) (?:a |an )?(\d+)\s*[- ]?(seconds?|minutes?|hours?) timer(?: (?:called|for) (.{1,120}))?',value)
    reminder=re.fullmatch(r'remind me in (\d+) (seconds?|minutes?|hours?) to (.{1,120})',raw,re.I)
    if match or reminder:
        m=match or reminder
        seconds=int(m[1])*({'second':1,'minute':60,'hour':3600}[m[2].lower().rstrip('s')])
        return ToolCall(name='timer',arguments={'action':'create','seconds':seconds,'label':m[3] or 'Timer'})
    named_timer=re.fullmatch(r'(?:set|start) (?:a |an )?(\d+)\s*[- ]?(seconds?|minutes?|hours?) ([a-z][a-z ]{0,59}) timer',value)
    if named_timer:
        seconds=int(named_timer[1])*{'second':1,'minute':60,'hour':3600}[named_timer[2].rstrip('s')]
        return ToolCall(name='timer',arguments={'action':'create','seconds':seconds,'label':named_timer[3].title()})
    spoken_timer=re.fullmatch(r'(?:set|start) (?:a |an )?([a-z-]+(?: [a-z-]+)?) (seconds?|minutes?|hours?) (?:([a-z][a-z ]{0,59}) )?timer',value.replace('-',' '))
    if spoken_timer:
        units={name:i for i,name in enumerate(['zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve','thirteen','fourteen','fifteen','sixteen','seventeen','eighteen','nineteen'])}
        tens={'twenty':20,'thirty':30,'forty':40,'fifty':50,'sixty':60,'seventy':70,'eighty':80,'ninety':90}
        number=spoken_timer[1].replace('-',' ').split();amount=None
        if len(number)==1:amount=units.get(number[0],tens.get(number[0]))
        elif number[0] in tens and number[1] in units and 1<=units[number[1]]<=9:amount=tens[number[0]]+units[number[1]]
        if amount is not None and amount>0:
            return ToolCall(name='timer',arguments={'action':'create','seconds':amount*{'second':1,'minute':60,'hour':3600}[spoken_timer[2].rstrip('s')],'label':(spoken_timer[3] or 'Timer').title()})
    match=re.fullmatch(r'cancel (?:the )?timer ([a-f0-9-]{36})',value)
    if match:return ToolCall(name='timer',arguments={'action':'cancel','id':match[1]})
    match=re.fullmatch(r'remember that (.{1,240})',raw,re.I)
    if match:return ToolCall(name='remember',arguments={'name':'Preference '+hashlib.sha256(match[1].encode()).hexdigest()[:8],'value':match[1]})
    match=re.fullmatch(r'(?:show(?: me)?|open|find|browse) (?:the )?(?:latest |recent )?(earth|space|satellite|telescope)(?: (?:imagery|images|observations|pictures))?',value)
    if match:return ToolCall(name='observatory',arguments={'category':'Earth' if match[1] in ('earth','satellite') else 'Space','show':value.startswith(('show','open'))})
    if value in {'open observatory','show observatory','list observatory sources','discover observatory sources'}:
        return ToolCall(name='observatory',arguments={'show':value.startswith(('open','show'))})
    media_reference=re.fullmatch(r'(pause|resume) (?:this|it|this (?:movie|music|video|song))',value)
    if media_reference:
        return ToolCall(name='media',arguments={'action':media_reference[1]})
    if value=='next media':return ToolCall(name='media',arguments={'action':'next'})
    if re.fullmatch(r'(?:stop|pause|resume) (?:playing )?(?:the )?(?:video|movie|film|music|audio|media|radio|playback)',value):
        return ToolCall(name='media',arguments={'action':value.split()[0]})
    match=re.fullmatch(r'play (?:the )?(iss|radio jove|mbo radio|aj4co radio|goes east|goes west|solar radio recording|jupiter radio samples|my music|music)',value)
    if match:
        source={'iss':'nasa-iss','radio jove':'jove-spectrograph','mbo radio':'mbo-radio','aj4co radio':'aj4co-radio','goes east':'loop:goes-east','goes west':'loop:goes-west','solar radio recording':'jove-solar-2000','jupiter radio samples':'jove-jupiter-samples'}.get(match[1])
        return ToolCall(name='media',arguments={'action':'play','source':source}) if source else ToolCall(name='unavailable',arguments={'feature':'YouTube Music'})
    if re.fullmatch(r'how many (?:of the )?(?:lights|lamps|bulbs) are (?:currently )?on(?: right now)?', clock_text):
        intent=Intent(request='status',scope='all',only_on=True,count_only=True)
        return ToolCall(name='lighting',arguments=intent.model_dump(exclude_none=True))
    if value in {'which lights are on','what lights are on','list lighting areas','list rooms','light status'}:
        intent=Intent(request='areas' if value in ('list lighting areas','list rooms') else 'status',scope='all',only_on=' on' in value)
        return ToolCall(name='lighting',arguments=intent.model_dump(exclude_none=True))
    bare=re.fullmatch(r'(?:turn|switch) (?:the lights (on|off)|(on|off) (?:the )?lights)', value)
    if bare:
        if not room.strip() or room.strip().casefold() in {'all','everywhere','all lights','previous'}:
            return ToolCall(name='clarify_room')
        intent=Intent(request='change',targets=[room.strip()],change=Change(action=bare[1] or bare[2]))
        return ToolCall(name='lighting',arguments={**intent.model_dump(exclude_none=True),'assigned_room':True})
    status=re.fullmatch(r"(?:is|are) (?:the )?([\w '’-]{1,100}?) (?:lights?|lamps?) (?:on|off)",value)
    if status:
        return ToolCall(name='lighting',arguments=Intent(request='status',targets=[status[1]]).model_dump(exclude_none=True))
    adjust=re.fullmatch(r'make (?:it|them) (?:a (?:little|bit) )?(brighter|dimmer)',value)
    if adjust:
        intent=Intent(request='change',scope='previous',change=Change(action='adjust',delta=10 if adjust[1]=='brighter' else -10))
        return ToolCall(name='lighting',arguments=intent.model_dump(exclude_none=True))
    match=re.fullmatch(r'(?:turn|switch) (them|it|those|the lights) (?:back )?(on|off)',value)
    if match:
        return ToolCall(name='lighting',arguments=Intent(request='change',scope='previous',change=Change(action=match[2])).model_dump(exclude_none=True))
    match=re.fullmatch(r'(?:turn|switch) (on|off) (?:the )?(.+?) (?:lights?|lamps?|bulbs?)',value)
    alternate=re.fullmatch(r'(?:turn|switch) (?:the )?(.+?) (?:lights?|lamps?|bulbs?) (on|off)',value)
    if match or alternate:
        action,target=(match[1],match[2]) if match else (alternate[2],alternate[1])
        intent=Intent(request='change',scope='all' if target=='all' else 'targets',targets=[] if target=='all' else [target],change=Change(action=action))
        return ToolCall(name='lighting',arguments=intent.model_dump(exclude_none=True))
    # A bare room power request still uses the allowlisted resolver. Unknown
    # names ask for clarification immediately instead of spending an LLM turn.
    room_power=re.fullmatch(r'(?:turn|switch) (on|off) (?:the )?([\w][\w \'’-]{0,159})',value)
    if room_power and not re.search(r'\b(?:and|or|except|excluding|but|apart|if|unless)\b',room_power[2]):
        return ToolCall(name='lighting',arguments=Intent(request='change',targets=[room_power[2]],change=Change(action=room_power[1])).model_dump(exclude_none=True))
    room_status=re.fullmatch(r'(?:what is|what\'s|check) (?:the )?(.+?) lights?(?: status)?',value)
    if room_status:
        return ToolCall(name='lighting',arguments=Intent(request='status',targets=[room_status[1]]).model_dump(exclude_none=True))
    match=re.fullmatch(r'(?:set|dim) (?:the )?(.+?) lights? to (\d{1,3})(?:%| percent)',value)
    if match:
        return ToolCall(name='lighting',arguments=Intent(request='change',targets=[match[1]],change=Change(action='brightness',brightness=int(match[2]))).model_dump(exclude_none=True))
    match=re.fullmatch(r'make (?:the )?(.+?) lights? ('+'|'.join(NAMED_COLORS)+')',value)
    if match:return ToolCall(name='lighting',arguments=Intent(request='change',targets=[match[1]],change=Change(action='color',color=match[2])).model_dump(exclude_none=True))
    match=re.fullmatch(r'(?:activate|run|set) (?:the )?(.+?) scene',value)
    if match:return ToolCall(name='scene',arguments={'name':match[1]})
    return None


class AssistantTools:
    def __init__(self, store, lighting, observatory, media, router, household_timezone="America/Chicago"):
        self.household_zone = ZoneInfo(household_timezone)
        self.store,self.lighting,self.observatory,self.media,self.router=store,lighting,observatory,media,router
        if lighting is not None:lighting.guard=self.confirm_large_lighting

    def capabilities(self):
        return [
            {'name':'lighting','available':self.lighting is not None},
            {'name':'entity_status','available':self.lighting is not None,'scope':'allowlisted lights'},
            {'name':'scenes','available':bool(self.lighting and self.lighting.lighting.config.allow_scenes),'confirmation':True},
            {'name':'observatory','available':self.observatory is not None}, {'name':'media','available':self.media is not None,'execution':'terminal acknowledgement required'},
            {'name':'timers','available':True,'delivery':'foreground terminals only'},
            {'name':'weather','available':False},{'name':'plex','available':False},{'name':'cameras','available':False},
            {'name':'xbox','available':False},{'name':'handoff','available':False}]

    @staticmethod
    def result(text,name,status='succeeded',**data):
        return Answer(text,'local_tool','astra-tools',tool={'name':name,'status':status,**data},route_reason='Validated deterministic local action; no language model required.')

    async def begin(self, terminal, request_id, digest):
        await asyncio.to_thread(self.store.begin_action,terminal,request_id,digest)

    async def confirm_large_lighting(self, terminal, request_id, command):
        if len(command.entities)<=8:return None
        key=await asyncio.to_thread(self.store.pending,terminal,{'name':'lighting_control','arguments':command.model_dump(mode='json')})
        return {'name':'lighting','status':'confirmation_required','confirmation':{'id':key,'message':f'Change {len(command.entities)} lights?','expires_in':120}}

    def lighting_adapter(self,text,previous,terminal,request_id,digest):
        if self.lighting is None:return None
        # Only plausible lighting instructions reach the planner; basic chat is one model call.
        value=command_text(text).casefold()
        clarification=bool(previous.get('pending') and len(value.split())<=5 and not re.match(r'^(?:what|why|how|when|who|could|would|can|start|set|play|open|show)\b',value))
        if not clarification and not re.search(r'\b(light|lights|lamp|lamps|brighter|dimmer)\b|^(?:turn|switch|dim|make|set)\b',value):return None
        async def plan(adapter):
            operation=await self.lighting.for_turn(text,previous,terminal,request_id)(adapter)
            if operation is None:return None
            async def execute():
                await self.begin(terminal,request_id,digest)
                answer=await operation()
                if answer is not None and answer.tool is None:answer.tool={'name':'lighting','status':'reported','result':'See confirmed per-device result.'}
                return answer
            return execute
        return plan

    def planner(self,text,previous,terminal,request_id,preferences,digest):
        lighting = self.lighting_adapter(text,previous,terminal,request_id,digest)
        value=command_text(text).casefold()
        candidate=bool(re.match(r"^(?:could you|would you|can you|i want you to|please|start|set|open|show|play|pause|stop|resume|activate|remind me)\b",value)
            and re.search(r"\b(timer|remind|radio|media|imagery|observatory|scene|earth|satellite|video)\b",value)
            and not re.search(r"\b(how|if|example|code|script|not|never|don't)\b",value))
        if lighting is None and not candidate:return None
        async def plan(adapter):
            if lighting is not None:
                operation=await lighting(adapter)
                if operation is not None:return operation
            if not candidate:return None
            structured=getattr(adapter,'structured',None)
            if structured is None:return None
            response=await structured(COMMAND_PROMPT,[{'role':'user','content':text}],CommandPlan.model_json_schema())
            try:
                parsed=CommandPlan.model_validate_json(response.text)
            except ValueError:
                raise ProviderError('invalid_tool_plan','The model returned an invalid command plan. No action was taken.',502,False) from None
            if parsed.action=='chat':return None
            if parsed.action=='timer_create':call=ToolCall(name='timer',arguments={'action':'create','seconds':parsed.seconds,'label':parsed.target or 'Timer'})
            elif parsed.action=='timer_list':call=ToolCall(name='timer',arguments={'action':'list'})
            elif parsed.action.startswith('media_'):call=ToolCall(name='media',arguments={'action':parsed.action[6:],'source':parsed.target})
            elif parsed.action=='observatory':call=ToolCall(name='observatory',arguments={'category':parsed.target or 'All Sources','show':True})
            else:call=ToolCall(name='scene',arguments={'name':parsed.target})
            async def execute():
                return await self.run(call,text,previous,terminal,request_id,preferences,digest)
            return execute
        return plan

    async def run(self, call, text, previous, terminal, request_id, preferences, digest):
        args=call.arguments
        if call.name in {"clock", "date", "timezone"}:
            now = datetime.now(self.household_zone)
            if call.name == "clock":
                time_text = now.strftime("%I:%M %p %Z").lstrip("0")
                return self.result(f"It is {time_text}.", "clock")
            if call.name == "timezone":
                return self.result(f"The household time zone is {self.household_zone.key} ({now:%Z}, UTC{now:%z}).", "timezone")
            return self.result(f"Today is {now:%A, %B} {now.day}, {now.year}.", "date")
        if call.name=='clarify_room':return self.result('Which room?', 'lighting','clarification_required')
        if call.name=='clarify_remaining':return self.result('Do you mean a timer or media playback?', 'context','clarification_required')
        if call.name=='identity':
            return self.result("I’m ASTRA.", "identity")
        if call.name=='unavailable':return self.result(f"{args.get('feature','This integration')} is not configured or implemented on this Core.",call.name,'unavailable')
        if call.name=='health':
            return self.result(f'ASTRA Core is reachable. Terminal {terminal}. Mode: {preferences["mode"]}. This reply used a local tool; no GPT request was made.','health',capabilities=self.capabilities())
        if call.name=='lighting':
            assigned=args.get('assigned_room',False)
            intent=Intent.model_validate({k:v for k,v in args.items() if k!='assigned_room'})
            if self.lighting is None:return self.result('Home Assistant lighting is not enabled.','lighting','unavailable')
            await self.begin(terminal,request_id,digest)
            answer=await self.lighting.execute(intent,text,previous,terminal,request_id,Answer('','local_tool','astra-tools'), **({'assigned_room':True} if assigned else {}))
            if answer is None:return self.result('Specify the light or room to change.','lighting','clarification_required')
            if answer.tool is None:answer.tool={'name':'lighting','status':'reported'}
            answer.route_reason='Matched a validated local lighting command; model inference bypassed.'
            return answer
        if call.name=='scene':
            arg=SceneArgs.model_validate(args)
            if not self.lighting or not self.lighting.lighting.config.allow_scenes:return self.result('No Home Assistant scenes are allowlisted.','scene','unavailable')
            scenes=await self.lighting.lighting.scene_choices()
            choices=[item for item in scenes if spoken_name(arg.name) in {spoken_name(item['name']),spoken_name(item['id'])}]
            if len(choices)!=1:return self.result('Specify one allowlisted scene name.','scene','clarification_required')
            key=await asyncio.to_thread(self.store.pending,terminal,{'name':'scene','arguments':{'id':choices[0]['id']}})
            return self.result('Confirm scene activation before I send it to Home Assistant.','scene','confirmation_required',confirmation={'id':key,'message':'Activate '+choices[0]['name']+'?','expires_in':120})
        if call.name=='remember':
            arg=RememberArgs.model_validate(args)
            if not preferences['memory_enabled']:return self.result('Persistent memory is disabled; no preference was saved.','remember','unavailable')
            if SENSITIVE.search(arg.name+' '+arg.value):return self.result('Secrets and sensitive identifiers are not saved as conversational preferences.','remember','rejected')
            await self.begin(terminal,request_id,digest)
            await asyncio.to_thread(self.store.facts,terminal,arg.name,arg.value,profile=preferences.get("context_profile","family"))
            return self.result('Saved that preference. You can view or delete it in Memory.','remember')
        if call.name=='timer':
            arg=TimerArgs.model_validate(args)
            if arg.action=='create':
                if arg.seconds is None:raise ValueError('Specify timer seconds.')
                await self.begin(terminal,request_id,digest)
                timers=await asyncio.to_thread(self.store.timers,terminal,label=arg.label,seconds=arg.seconds,request_id=request_id)
                return self.result(f'{arg.label} set for {arg.seconds} seconds. Alerts are delivered while ASTRA is open.','timer',timers=timers)
            if arg.action in ('cancel','pause','resume','add'):
                before=await asyncio.to_thread(self.store.timers,terminal)
                matches=[t for t in before if (t['id']==arg.id if arg.id else not arg.label or t['label'].casefold()==arg.label.casefold())]
                if len(matches)!=1:return self.result('Specify one named active or paused timer.','timer','clarification_required')
                current=matches[0]
                required={'pause':'active','resume':'paused'}.get(arg.action)
                if required and current['state']!=required:
                    return self.result('That timer is already '+current['state']+'.','timer','unchanged',timers=before)
                await self.begin(terminal,request_id,digest)
                change={arg.action:matches[0]['id']}
                if arg.action=='add':change['extra_seconds']=arg.seconds
                after=await asyncio.to_thread(self.store.timers,terminal,**change)
                updated=next((t for t in after if t['id']==current['id']),None)
                verified=(updated is None if arg.action=='cancel' else updated is not None and
                          (updated['state']=={'pause':'paused','resume':'active'}[arg.action] if required else
                           updated['due']>=current['due']+arg.seconds))
                if not verified:return self.result('I could not verify the timer change.','timer','unconfirmed',timers=after)
                return self.result('Timer '+{'cancel':'cancelled','pause':'paused','resume':'resumed','add':'extended'}[arg.action]+'.','timer',timers=after)
            timers=await asyncio.to_thread(self.store.timers,terminal)
            return self.result('No active timers.' if not timers else '\n'.join(f"{item['label']}: {max(0,round(item['remaining'] if item['state']=='paused' else item['due']-time.time()))} seconds remaining{', paused' if item['state']=='paused' else ''}" for item in timers),'timer',timers=timers)
        if call.name=='observatory':
            arg=ObservationArgs.model_validate(args)
            catalog=await self.observatory.catalog('all')
            items=[item for item in catalog['items'] if arg.category=='All Sources' or item['category']==arg.category]
            if not items:return self.result('No observations are currently available for that selection.','observatory','unavailable')
            if not arg.show:
                return self.result('\n'.join(f"{item['title']} / {item['time_label']} / {item['credits']}" for item in items[:4]),'observatory',observations=items[:4])
            await self.begin(terminal,request_id,digest)
            return self.terminal_action('open_observatory',{'category':arg.category},request_id,'Opening the Observatory; waiting for the terminal.','observatory')
        if call.name=='media':
            arg=MediaArgs.model_validate(args)
            source={}
            if arg.action=='play':
                try:
                    catalog=await asyncio.wait_for(self.media.catalog(),timeout=5)
                except (OSError,TimeoutError,ProviderError):
                    return self.result("I couldn't verify that media source right now.",'media','unavailable')
                source=next((item for item in catalog['sources'] if item['id']==arg.source),{})
                if not source or not (source.get('available') or source.get('stream_url')):return self.result('That media source is not available.','media','unavailable')
                if source.get('engine')=='youtube' and catalog.get('cached'):return self.result('Refresh official video discovery before playing a cached live link.','media','unavailable')
            await self.begin(terminal,request_id,digest)
            return self.terminal_action('media_'+arg.action,{'source':arg.source},request_id,'Media command sent; waiting for actual terminal playback state.','media')
        raise ValueError('Unknown tool.')

    def terminal_action(self, action, args, request_id, text, name):
        return self.result(text,name,'pending',terminal_action={'id':request_id,'action':action,'arguments':args,'state':'pending','expires':time.time()+60})

    async def confirm(self, terminal, request_id, digest, key, accepted):
        command=await asyncio.to_thread(self.store.consume_pending,terminal,key)
        if not accepted:return self.result('Action cancelled.','confirmation','cancelled')
        await self.begin(terminal,request_id,digest)
        if command['name']=='lighting_control':
            from .home.tools import result_text
            control=Control.model_validate({**command['arguments'],'request_id':request_id})
            result=await self.lighting.lighting.control(terminal,control)
            return self.result(result_text(result),'lighting',result.status)
        if command['name']=='scene':
            result=await self.lighting.lighting.activate_scene(command['arguments']['id'])
            return self.result(result['text'],'scene','confirmed' if result['confirmed'] else 'unconfirmed')
        raise ValueError('Invalid confirmation action.')
